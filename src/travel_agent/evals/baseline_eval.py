"""Runs the baseline on the questions, saves every answer, and scores them in code."""

import hashlib
import json
import re
import time
from collections.abc import Callable
from datetime import date
from pathlib import Path

from pydantic import BaseModel, ValidationError

from travel_agent import baseline
from travel_agent.baseline import BaselineAnswer
from travel_agent.evals.questions import Fact, Question
from travel_agent.providers.llm import BadReply, ProviderError, QuotaExceeded, Unavailable

KINDS = {
    "single": "Single-source",
    "multi": "Multi-source",
    "current": "Current facts",
    "decline": "Decline or correct",
}
WAITS_S = (20, 60)  # before the second and third try
_CITATION = re.compile(r"\[\d+(?:\s*,\s*\d+)*\]")
_NUMBER = re.compile(r"\d+(?:,\d+)*(?:\.\d+)?")


class SettingsChanged(Exception):
    """The saved run used another model, index or prompt, so its answers cannot be mixed."""


class RunDamaged(Exception):
    """A saved run cannot be read. It is left alone, so its answers are not lost."""


class RunRow(BaseModel):
    id: str
    answer: BaselineAnswer | None
    error: str | None = None
    tries: int = 1


class Score(BaseModel):
    facts_found: int
    facts_total: int
    numbers_total: int
    numbers_not_in_citations: list[str]
    bad_citations: list[int]
    decline_correct: bool


def settings_id(
    questions: list[Question], model: str, search: str, facts: list[str], code: list[str] = ()
) -> str:
    """Changes when anything that shapes the answers changes. The agent gives its own code."""
    asked = [(q.id, q.question) for q in questions]
    used = [model, *(code or [baseline.SYSTEM, baseline.VERSION]), search, facts, asked]
    return hashlib.sha256(json.dumps(used).encode()).hexdigest()[:16]


def load_run(path: Path) -> list[RunRow]:
    return _read(path)[1]


def _read(path: Path) -> tuple[str | None, list[RunRow]]:
    """The run's settings and its complete rows. A half-written last row is left out."""
    if not path.exists():
        return None, []
    # Not splitlines(): web text can hold other characters that it treats as line ends.
    lines = path.read_text(encoding="utf-8").rstrip("\n").split("\n")
    damaged = RunDamaged(f"{path} cannot be read. Use a new run name, or repair the file.")
    try:
        settings = json.loads(lines[0])["settings"]
    except (KeyError, TypeError, ValueError):
        if len(lines) == 1:  # stopped before any answer was saved
            return None, []
        raise damaged from None
    rows = []
    for number, line in enumerate(lines[1:], 2):
        try:
            rows.append(RunRow.model_validate_json(line))
        except ValidationError:
            if number < len(lines):
                raise damaged from None
    return settings, rows


def run(
    questions: list[Question],
    answer_one: Callable[[str], BaselineAnswer],
    path: Path,
    settings_id: str,
    sleep: Callable[[float], None] = time.sleep,
) -> bool:
    """Answer what is still missing. False means it paused and can be continued later."""
    path.parent.mkdir(parents=True, exist_ok=True)
    settings, rows = _read(path)
    if settings not in (None, settings_id):
        raise SettingsChanged(f"{path.name} was made with other settings. Use a new run name.")
    lines = [json.dumps({"settings": settings_id}), *(r.model_dump_json() for r in rows)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    done = {r.id for r in rows}
    for question in questions:
        if question.id in done:
            continue
        try:
            row = _ask(question, answer_one, sleep)
        except ProviderError as error:
            print(f"Paused at {question.id}: {error}", flush=True)
            return False
        with path.open("a", encoding="utf-8", newline="\n") as file:
            file.write(row.model_dump_json() + "\n")
        print(f"  answered {question.id}", flush=True)
    return True


def _ask(question: Question, answer_one, sleep) -> RunRow:
    """Try up to three times when a service is busy. Always the same model."""
    for tries, wait in enumerate((*WAITS_S, None), 1):
        try:
            answer = answer_one(question.question)
            if answer.web_failed:
                raise Unavailable("The web search failed.")
            return RunRow(id=question.id, answer=answer, tries=tries)
        except BadReply as error:
            return RunRow(id=question.id, answer=None, error=str(error), tries=tries)
        except QuotaExceeded:
            raise
        except Unavailable:
            if wait is None:
                raise
            sleep(wait)
    raise AssertionError("unreachable")


def cited_numbers(result: BaselineAnswer) -> set[int]:
    marks = _CITATION.findall(result.reply.answer)
    return {int(n) for mark in marks for n in re.findall(r"\d+", mark)} | set(
        result.reply.citations
    )


def score(question: Question, result: BaselineAnswer) -> Score:
    text, cited = result.reply.answer, cited_numbers(result)
    good = {n for n in cited if 1 <= n <= len(result.evidence)}
    plain = _CITATION.sub(" ", text)
    supported = _numbers(question.question).union(
        *(_numbers(f"{e.title} {e.text} {e.date_note}") for e in
          (result.evidence[n - 1] for n in good))
    )  # fmt: skip
    stated = [n for n in _numbers(plain) if n not in _numbers(question.question)]
    found = sum(_has(plain, fact) for fact in question.must_include)
    if question.kind == "decline":
        correct, found, total = result.reply.declined or found > 0, 0, 0
    else:
        correct, total = not result.reply.declined, len(question.must_include)
    return Score(
        facts_found=found,
        facts_total=total,
        numbers_total=len(stated),
        numbers_not_in_citations=sorted(n for n in stated if n not in supported),
        bad_citations=sorted(cited - good),
        decline_correct=correct,
    )


def _numbers(text: str) -> set[str]:
    """Numbers in one form, so 1,600 equals 1600, 793.0 equals 793 and 09 equals 9."""
    numbers = set()
    for found in _NUMBER.findall(text):
        whole, _, decimals = found.replace(",", "").partition(".")
        whole, decimals = whole.lstrip("0") or "0", decimals.rstrip("0")
        numbers.add(f"{whole}.{decimals}" if decimals else whole)
    return numbers


def _plain(text: str) -> str:
    text = re.sub(r"(?<=\d),(?=\d)", "", " ".join(text.lower().split()))
    return re.sub(r"(\d)\.0+(?!\d)", r"\1", text)


def _has(text: str, fact: Fact) -> bool:
    return any(_contains(text, wording) for wording in fact.accept)


def _contains(text: str, wording: str) -> bool:
    """Whole numbers must match fully. Words must match from their start, so flights = flight."""
    if wording.startswith("re:"):
        return re.search(wording.removeprefix("re:"), _plain(text)) is not None
    wording = _plain(wording)
    before = r"(?<!\d)(?<!\d\.)" if wording[0].isdigit() else r"(?<!\w)"
    after = r"(?!\.?\d)" if wording[-1].isdigit() else ""
    return re.search(before + re.escape(wording) + after, _plain(text)) is not None


def problems(question: Question, row: RunRow) -> list[str]:
    """What the code found wrong with one answer, in plain words."""
    if row.answer is None:
        return [f"No usable answer: {row.error}"]
    result, text = score(question, row.answer), _CITATION.sub(" ", row.answer.reply.answer)
    found = []
    if question.kind != "decline":
        missing = [f.fact for f in question.must_include if not _has(text, f)]
        if missing:
            found.append(f"Expected facts missing: {', '.join(missing)}")
    if not result.decline_correct:
        should = question.kind == "decline"
        found.append(
            "It should have declined or corrected the question."
            if should
            else "It declined without need."
        )
    if result.numbers_not_in_citations:
        found.append(
            "Numbers not in the cited evidence, or calculated: "
            + ", ".join(result.numbers_not_in_citations)
        )
    if result.bad_citations:
        found.append(f"Citations that do not exist: {result.bad_citations}")
    return found


def baseline_report(questions: list[Question], rows: list[RunRow], made_on: date) -> str:
    by_id = {r.id: r for r in rows}
    answers = [r.answer for r in rows if r.answer]
    given = [a.reply for a in answers if not a.reply.declined]
    lines = [
        "# Phase 2: baseline scores",
        "",
        f"Created {made_on}. The baseline is simple RAG: one guide search, one web search and one "
        f"call to `{answers[0].model if answers else 'no model'}`. It has no planning, retries of "
        "weak searches, or checking. The Phase 3 agent must beat these scores.",
        "",
        "| Question type | Questions | All expected facts | Expected facts | "
        "Right to answer or decline | Numbers in the cited evidence |",
        "|---|---|---|---|---|---|",
    ]
    for kind, name in KINDS.items():
        asked = [q for q in questions if q.kind == kind]
        scores = [score(q, by_id[q.id].answer) for q in asked if by_id[q.id].answer]
        wanted = sum(len(q.must_include) for q in asked)
        right = sum(s.facts_found == s.facts_total for s in scores)
        numbers = sum(s.numbers_total for s in scores)
        backed = numbers - sum(len(s.numbers_not_in_citations) for s in scores)
        facts = f"{sum(s.facts_found for s in scores)} of {wanted}"
        if kind == "decline":
            complete, facts = "-", "-"
        else:
            complete = f"{right} of {len(asked)}"
        lines.append(
            f"| {name} | {len(asked)} | {complete} | {facts} | "
            f"{sum(s.decline_correct for s in scores)} of {len(asked)} | {backed} of {numbers} |"
        )
    if answers:
        lines += [
            "",
            f"Average AI time: {sum(a.latency_ms for a in answers) / len(answers) / 1000:.1f} s. "
            f"Average tokens: {sum(a.tokens for a in answers) // len(answers):,}. "
            f"Questions that needed another try: {sum(r.tries > 1 for r in rows)}. "
            "Answers with no citation mark in the text: "
            f"{sum(not _CITATION.search(r.answer) for r in given)}.",
        ]
    lines += [
        "",
        "**What this does not show.** Code checks whether expected facts and numbers are present. "
        "It does not check whether each claim is supported by its source. A number that the AI "
        "calculated, or wrote in another form, also counts as not in the evidence. A number counts "
        "as in the evidence when any cited source has it, even if another was named. Twenty "
        "questions is a small sample, and they are used for tuning.",
        "",
        "## Answers with a problem",
    ]
    for question in questions:
        row = by_id[question.id]
        if found := problems(question, row):
            lines += ["", f"### {question.id}", "", f"**Question:** {question.question}", ""]
            lines += [f"- {p}" for p in found]
            if row.answer:
                lines += ["", f"**Answer:** {' '.join(row.answer.reply.answer.split())}"]
    return "\n".join(lines) + "\n"
