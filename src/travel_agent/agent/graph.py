"""The research agent: plan, search, grade, calculate and write, as a LangGraph graph."""

import operator
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from pydantic import BaseModel

from travel_agent.agent.budget import Budget, Caller, LimitReached, Limits
from travel_agent.agent.calculate import Calculation, calculate
from travel_agent.agent.check import check_claims
from travel_agent.agent.grade import Rejection, grade
from travel_agent.agent.plan import STOPPED, Plan, Step, make_plan
from travel_agent.agent.sources import Sources, month_of
from travel_agent.agent.write import (
    Claim,
    Draft,
    Removed,
    apply_rules,
    decline_reason,
    is_entry,
    write,
)
from travel_agent.baseline import BaselineAnswer, BaselineReply
from travel_agent.providers.llm import BadReply, LLMClient, ProviderError
from travel_agent.providers.search import WebResult
from travel_agent.retrieval.index import GuideIndex
from travel_agent.retrieval.lookup import Evidence, country_facts, guides_in, places_in
from travel_agent.store import Store

NOT_GRADED = "The evidence could not be checked, so there is no answer. These sources were found."
NOT_WRITTEN = "The answer could not be written. These sources were found."
NOT_CHECKED = "The answer could not be checked, so only the sources found are shown."
NO_CHECKER = "Claims were not checked by a second model."
BASIC = "Basic coverage: only the country guide and key facts are stored for {}."
OLD_YEARS = 2  # a price or opening time from an older page is looked up again
CONFIRM_ENTRY = (
    "Entry rules change often. Confirm this with the embassy or the official visa site before you "
    "book."
)

NO_ENTRY = (
    "Entry rules were looked up, but none could be confirmed. Check with the embassy or the "
    "official visa site before you book."
)
SOME_ENTRY = "Some entry rules could not be confirmed, so this answer does not cover all of them."


@dataclass
class AgentParts:
    index: GuideIndex
    store: Store
    client: LLMClient
    backup: LLMClient | None
    web: Callable[[str, list[str]], list[WebResult]]
    official: dict[str, dict[str, list[str]]]
    today: date
    strict: bool = False  # scored runs raise an outage, so that they can pause
    sleep: Callable[[float], None] = time.sleep
    checker: LLMClient | None = None  # from another company than the writer
    checker_backup: LLMClient | None = None


class Trace(BaseModel):
    plan: Plan
    notes: list[str]  # searches made, failures and backup use
    rejected: list[Rejection]
    removed: list[Removed]
    disputed: list[Claim] = []  # kept, but another source gives another value
    stopped_early: str = ""  # the limit that was reached
    ai_calls: int
    tokens: int
    web_searches: int
    seconds: float


class AgentAnswer(BaseModel):
    question: str
    claims: list[Claim]
    not_found: list[str]
    declined: bool
    message: str
    evidence: dict[int, Evidence]
    trace: Trace
    model: str
    web_failed: bool
    warnings: list[str] = []  # failures that the user should know about
    unverified: list[Removed] = []  # claims removed by the rules or the checker
    checker: str = ""  # the checker model, when one was used

    def as_baseline(self) -> BaselineAnswer:
        parts = [f"{c.text} {' '.join(f'[{i}]' for i in c.evidence_ids)}" for c in self.claims]
        if self.not_found:
            parts.append(f"Not found: {'; '.join(self.not_found)}.")
        if self.message:
            parts.append(self.message)
        return BaselineAnswer(
            question=self.question,
            reply=BaselineReply(
                answer=" ".join(parts),
                citations=sorted({i for c in self.claims for i in c.evidence_ids}),
                declined=self.declined,
            ),
            evidence=list(self.evidence.values()),  # numbered from 1 without gaps
            web_failed=self.web_failed,
            model=self.model,
            tokens=self.trace.tokens,
            latency_ms=round(self.trace.seconds * 1000),
            trace=self.trace.model_dump(mode="json"),
        )


class State(TypedDict, total=False):
    question: str
    plan: Plan
    steps: list[Step]  # to search next
    rounds: int  # searches after the first
    evidence: Annotated[dict[int, Evidence], operator.or_]
    new: list[int]  # found, and not graded yet
    useful: list[int]
    rejected: Annotated[list[Rejection], operator.add]
    calculations: list[Calculation]
    retry: list[Step]
    found_by: list[tuple[Step, list[int]]]  # what each step of the last search found
    notes: Annotated[list[str], operator.add]
    warnings: Annotated[list[str], operator.add]
    stopped_early: str
    claims: list[Claim]
    removed: list[Removed]
    not_found: list[str]
    declined: bool
    message: str


def ask(
    question: str,
    parts: AgentParts,
    limits: Limits | None = None,
    progress: Callable[[str], None] = lambda step: None,
) -> AgentAnswer:
    """`progress` gets each step's name when it finishes, for a live screen."""
    limits = limits or Limits()
    budget = Budget(limits)
    caller = Caller(parts.client, parts.backup, budget, parts.sleep)
    sources = Sources(parts.index, parts.store, parts.web, parts.official, budget, question)
    checker = (
        Caller(parts.checker, parts.checker_backup, budget, parts.sleep) if parts.checker else None
    )
    graph = _graph(parts, limits, caller, sources, checker, progress)
    with tracing_context(enabled=False):  # nothing is sent to LangSmith
        end = graph.invoke({"question": question, "rounds": 0, "evidence": {}, "useful": []})
    entry = any(is_entry(c) for c in end.get("claims", []))
    asked = any(step.topic == "entry" for step in end["plan"].steps)
    lost = any(is_entry(r.claim) for r in end.get("removed", []))
    named = [question, *(name for step in end["plan"].steps for name in step.places)]
    return AgentAnswer(
        question=question,
        claims=end.get("claims", []),
        not_found=end.get("not_found", []),
        declined=end["declined"],
        message=end.get("message", ""),
        evidence=end["evidence"],
        trace=Trace(
            plan=end["plan"],
            notes=end.get("notes", []) + caller.notes + (checker.notes if checker else []),
            rejected=end.get("rejected", []),
            removed=end.get("removed", []),
            disputed=[c for c in end.get("claims", []) if c.label == "disputed"],
            stopped_early=end.get("stopped_early", ""),
            ai_calls=budget.ai_calls,
            tokens=budget.tokens,
            web_searches=budget.web_searches,
            seconds=budget.seconds,
        ),
        model=parts.client.model,
        checker=parts.checker.model if parts.checker else "",
        unverified=end.get("removed", []),
        web_failed=sources.web_error is not None,
        warnings=list(
            dict.fromkeys(
                [
                    *caller.notes,
                    *(checker.notes if checker else []),
                    *end.get("warnings", []),
                    *([CONFIRM_ENTRY] if entry else [NO_ENTRY] if asked else []),
                    *([SOME_ENTRY] if entry and lost else []),
                    *(BASIC.format(c) for c in _basic(named, parts.store)),
                ]
            )
        ),
    )


def _graph(
    parts: AgentParts,
    limits: Limits,
    caller: Caller,
    sources: Sources,
    checker: Caller | None,
    progress: Callable[[str], None],
):
    def plan(state: State) -> State:
        made = make_plan(state["question"], caller, parts.today)
        if made.kind == "official_help":
            numbers = emergency_numbers(state["question"], parts.store)
            lines = [f"{e.text} [{n}]" for n, e in numbers.items()]
            message = " ".join([made.message, *lines])
            return {"plan": made, "declined": True, "message": message, "evidence": numbers}
        if made.kind in STOPPED:
            return {"plan": made, "declined": True, "message": made.message}
        return {"plan": made, "steps": made.steps}

    def search(state: State) -> State:
        found, notes, stopped, by = {}, [], state.get("stopped_early", ""), []
        steps = state["steps"]
        # A guide can miss a closure, so hours are also looked up, unless Wikivoyage is asked.
        if state["rounds"] == 0 and "wikivoyage" not in state["question"].lower():
            steps = steps + [
                _on_web(s) for s in steps if s.source == "guide" and s.topic == "hours"
            ]
        for step in steps:
            try:
                evidence, more = sources.run(step, retry=state["rounds"] > 0)
            except LimitReached as limit:
                stopped = stopped or str(limit)
                continue  # stored sources can still answer their steps
            if parts.strict and sources.web_error:
                raise sources.web_error
            notes += more
            ids = [len(state["evidence"]) + len(found) + 1 + n for n in range(len(evidence))]
            found |= dict(zip(ids, evidence, strict=True))
            by.append((step, ids))
        return {
            "evidence": found, "new": list(found), "notes": notes, "stopped_early": stopped,
            "found_by": by,
        }  # fmt: skip

    def missing(state: State, useful: list[int]) -> list[Step]:
        """Steps of the first search with nothing kept, or only an old price, for the open web."""
        if state["rounds"] > 0 or sources.web_error:
            return []
        by = state.get("found_by", [])
        kept = {
            step.question
            for step, ids in by
            if (pages := [state["evidence"][i] for i in ids if i in useful])
            and not (step.topic in ("price", "hours") and _all_old(pages, parts.today))
        }
        empty = [
            _on_web(step)
            for step, ids in by
            if step.source in ("guide", "web") and step.question not in kept | sources.open_web
        ]
        return list({s.question: s for s in empty}.values())

    def check(state: State) -> State:
        """Grade what is new together with what was useful so far."""
        if not state["new"]:
            return {"retry": missing(state, state["useful"])}
        ids = [*state["useful"], *state["new"]]
        try:
            result = grade(state["question"], {i: state["evidence"][i] for i in ids}, caller)
        except LimitReached as limit:
            return {
                "retry": [],
                "message": "" if state["useful"] else NOT_GRADED,
                "stopped_early": state.get("stopped_early") or str(limit),
            }
        except ProviderError as error:
            if parts.strict and not isinstance(error, BadReply):
                raise
            return {
                "retry": [],
                "message": "" if state["useful"] else NOT_GRADED,
                "warnings": [f"{error} Some evidence could not be checked and was not used."],
            }
        # Grading can drop a passage that has the answer, so only a rejection removes evidence.
        refused = {r.evidence_id for r in result.rejected}
        useful = [i for i in ids if i not in refused]
        earlier = state.get("calculations", [])
        calculations = list({_same(c): c for c in [*earlier, *result.calculations]}.values())
        asked = result.retry if state["plan"].kind == "complex" else []
        retry = list({s.question: s for s in [*asked, *missing(state, useful)]}.values())
        return {
            "useful": useful,
            "rejected": result.rejected,
            "calculations": calculations,
            "retry": retry,
        }

    def after_check(state: State) -> str:
        again = state["rounds"] < limits.research_rounds and state["retry"]
        return "again" if again else "calculate"

    def again(state: State) -> State:
        return {"steps": state["retry"], "rounds": state["rounds"] + 1}

    def work_out(state: State) -> State:
        usable = {i: state["evidence"][i] for i in state["useful"]}
        results, notes = {}, []
        for item in state.get("calculations", []):
            result = calculate(item, usable)
            if isinstance(result, str):
                notes.append(result)
            else:
                results[len(state["evidence"]) + len(results) + 1] = result
        return {"evidence": results, "useful": [*state["useful"], *results], "notes": notes}

    def answer(state: State) -> State:
        if state.get("message"):
            return {"declined": True}
        if not state["useful"]:
            # A place with no guide, or in two countries, explains the gap.
            reasons = ("No stored guide is named", "is in more than one country")
            unknown = [n for n in state["notes"] if any(r in n for r in reasons)]
            asked = "; ".join(dict.fromkeys(s.question for s in state["plan"].steps))
            reason = f"No source with an answer was found. Searched for: {asked}"
            return {"declined": True, "message": " ".join([reason, *dict.fromkeys(unknown)])}
        useful = {i: state["evidence"][i] for i in sorted(state["useful"])}
        try:
            draft = write(state["question"], useful, caller, keep=int(checker is not None))
        except LimitReached as limit:
            stopped = state.get("stopped_early") or str(limit)
            return {"declined": True, "message": NOT_WRITTEN, "stopped_early": stopped}
        except ProviderError as error:
            if parts.strict and not isinstance(error, BadReply):
                raise
            return {"declined": True, "message": NOT_WRITTEN, "warnings": [str(error)]}
        claims, removed = apply_rules(draft, useful, state["question"])
        declined = draft.declined or not claims
        return {
            "claims": claims,
            "removed": removed,
            "not_found": [part.strip() for part in draft.not_found if part.strip()],
            "declined": declined,
            "message": decline_reason(draft, removed) if declined else "",
        }

    def verify(state: State) -> State:
        """A second model labels each claim. A check that cannot run gives no written answer."""
        if not state.get("claims"):
            return {}
        if checker is None:
            return {"warnings": [NO_CHECKER]}
        try:
            claims, removed = check_claims(
                state["question"], state["claims"], state["evidence"], checker, parts.sleep
            )
        except LimitReached as limit:
            stopped = state.get("stopped_early") or str(limit)
            return {
                "claims": [],
                "declined": True,
                "message": NOT_CHECKED,
                "stopped_early": stopped,
            }
        except ProviderError as error:
            if parts.strict and not isinstance(error, BadReply):
                raise
            return {
                "claims": [],
                "declined": True,
                "message": NOT_CHECKED,
                "warnings": [str(error)],
            }
        removed = [*state.get("removed", []), *removed]
        if claims:
            return {"claims": claims, "removed": removed}
        gaps = Draft(claims=[], not_found=state.get("not_found", []), declined=True)
        return {"claims": [], "removed": removed, "declined": True,
                "message": decline_reason(gaps, removed)}  # fmt: skip

    graph = StateGraph(State)
    nodes = (
        ("plan", plan), ("search", search), ("grade", check), ("again", again),
        ("calculate", work_out), ("write", answer), ("check", verify),
    )  # fmt: skip
    for name, node in nodes:
        graph.add_node(name, _reported(name, node, progress))
    graph.add_edge(START, "plan")
    graph.add_conditional_edges("plan", lambda s: END if s.get("declined") else "search")
    graph.add_edge("search", "grade")
    graph.add_conditional_edges("grade", after_check, ["again", "calculate"])
    graph.add_edge("again", "search")
    graph.add_edge("calculate", "write")
    graph.add_edge("write", "check")
    graph.add_edge("check", END)
    return graph.compile()


def emergency_numbers(question: str, store: Store) -> dict[int, Evidence]:
    """The stored emergency numbers of the countries named in the question. No AI is used."""
    countries = dict.fromkeys(place.country for place in guides_in(question, store))
    found = [e for c in countries for e in country_facts(c, store) if "emergency" in e.title]
    return dict(enumerate(found, 1))


def _basic(names: list[str], store: Store) -> list[str]:
    """The countries named here of which only the country guide is stored."""
    titles = store.all_titles()
    places = [store.get_place(t) for name in names for t in places_in(name, titles)]
    return [c for c in dict.fromkeys(p.country for p in places) if store.is_basic(c)]


def _all_old(pages: list[Evidence], today: date) -> bool:
    """Whether these are web pages whose newest date is years ago."""
    dates = [[month_of(d) for d in page.dates_in_text] for page in pages if page.kind == "web"]
    limit = (today.year - OLD_YEARS, today.month)
    return len(dates) == len(pages) and all(d and max(d) < limit for d in dates)


def _same(item: Calculation) -> str:
    """Calculations that differ only in capitals are one calculation."""
    return item.model_dump_json().lower()


def _on_web(step: Step) -> Step:
    return step.model_copy(update={"source": "web"})


def _reported(name: str, node: Callable[[State], State], progress: Callable[[str], None]):
    def run(state: State) -> State:
        update = node(state)
        progress(name)
        return update

    return run
