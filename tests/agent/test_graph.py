from dataclasses import replace
from datetime import UTC, date, datetime

import pytest
from conftest import make_guide

from travel_agent.agent.budget import Limits
from travel_agent.agent.check import Verdicts
from travel_agent.agent.grade import Grade
from travel_agent.agent.graph import NOT_CHECKED, AgentParts, ask
from travel_agent.agent.plan import Plan
from travel_agent.agent.write import NOT_CONFIRMED, Draft
from travel_agent.providers.llm import BadReply, LLMReply, ProviderError, QuotaExceeded
from travel_agent.providers.search import WebResult
from travel_agent.retrieval.index import Hit
from travel_agent.retrieval.passages import build_passages

NOW = datetime(2026, 12, 17, tzinfo=UTC)
GUIDE = {"question": "Kinkaku-ji price", "source": "guide", "places": ["Kyoto"], "topic": "price"}
WEB = GUIDE | {"source": "web"}


def plan(*steps, kind="complex", message=""):
    return Plan(kind=kind, steps=list(steps), message=message)


def grade(*useful, retry=(), calculations=(), rejected=()):
    return Grade(useful=list(useful), retry=list(retry), calculations=list(calculations),
                 rejected=list(rejected))  # fmt: skip


def draft(*ids, text="It costs ¥500.", topic="price", declined=False, not_found=()):
    claims = [{"text": text, "evidence_ids": list(ids), "topic": topic}] if ids else []
    return Draft(claims=claims, not_found=list(not_found), declined=declined)


class FakeClient:
    model = "m"

    def __init__(self, *replies):
        self.replies, self.prompts, self.schemas = list(replies), [], []

    def generate(self, prompt, *, system="", schema=None):
        self.prompts.append(prompt)
        self.schemas.append(schema.__name__)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return LLMReply(text="x", parsed=reply, provider="gemini", model="m",
                        input_tokens=100, output_tokens=10, latency_ms=1)  # fmt: skip


class FakeIndex:
    """Each search for a step finds the next passage. The user's own question finds nothing."""

    def __init__(self, passages):
        self.passages, self.asked, self.users = list(passages), [], []

    def search(self, question, *, limit):
        if not question.startswith(("Kinkaku-ji", "Nara")):
            self.users.append(question)
            return []
        self.asked.append(question)
        return [Hit(passage=self.passages.pop(0), score=1)] if self.passages else []


class FakeWeb:
    def __init__(self, error=None):
        self.error, self.asked = error, []

    def __call__(self, query, domains):
        self.asked.append(query)
        self.domains = [*getattr(self, "domains", []), domains]
        if self.error:
            raise self.error
        return [WebResult(url=f"https://mofa.go.jp/{len(self.asked)}", title="Page",
                          content=f"Page {len(self.asked)}", fetched_at=NOW)]  # fmt: skip


@pytest.fixture
def make(store, kyoto):
    store.replace_guides("Japan", [kyoto, make_guide(title="Nara", page_id=2)])
    passages = sorted(build_passages(kyoto), key=lambda p: p.listing != "Kinkaku-ji")

    def build(*replies, web=None, strict=False, checker=None):
        return AgentParts(
            index=FakeIndex(passages), store=store, client=FakeClient(*replies), backup=None,
            web=web or FakeWeb(), official={"Japan": {"entry": ["mofa.go.jp"]}},
            today=date(2026, 12, 17), strict=strict, sleep=lambda seconds: None,
            checker=checker,
        )  # fmt: skip

    return build


def test_an_answer_has_claims_with_evidence_and_a_trace(make):
    parts = make(plan(GUIDE), grade(1), draft(1))
    result = ask("How much?", parts)
    assert parts.index.users == ["How much?"]  # the guides are also searched with the question
    assert result.claims[0].text == "It costs ¥500. (guide edited 2024-05-01)"
    assert result.evidence[1].title == "Kyoto > See > Kinkaku-ji"
    assert not result.declined and result.message == ""
    assert (result.trace.ai_calls, result.trace.tokens, result.trace.web_searches) == (3, 330, 0)


@pytest.mark.parametrize("kind", ["out_of_scope", "needs_detail"])
def test_out_of_scope_uses_one_call_and_no_search(make, kind):
    parts = make(plan(kind=kind, message="Which passport do you have?"))
    result = ask("Do I need a visa?", parts)
    assert (result.declined, result.message) == (True, "Which passport do you have?")
    assert result.trace.ai_calls == 1 and parts.index.asked == [] and parts.web.asked == []


def test_weak_evidence_is_searched_again_at_most_twice(make):
    weak = grade(1, retry=[GUIDE])
    parts = make(plan(GUIDE), weak, grade(1, retry=[WEB]), grade(1, retry=[GUIDE]), draft(1))
    result = ask("x", parts)
    assert len(parts.index.asked) == 2 and len(parts.web.asked) == 1
    assert parts.client.schemas == ["Plan", "Grade", "Grade", "Grade", "Draft"]
    assert list(result.evidence) == [1, 2, 3]


def test_a_search_that_finds_nothing_new_is_not_graded_again(make):
    parts = make(plan(GUIDE), grade(1, retry=[GUIDE]), draft(1))
    parts.index.passages = parts.index.passages[:1]
    assert ask("x", parts).claims
    assert parts.client.schemas == ["Plan", "Grade", "Draft"]


def test_a_simple_question_is_not_searched_again(make):
    parts = make(plan(GUIDE, kind="simple"), grade(1, retry=[GUIDE]), draft(1))
    assert ask("x", parts).claims
    assert len(parts.index.asked) == 1


def test_rejected_evidence_never_reaches_the_writer(make):
    no = {"evidence_id": 1, "reason": "another place"}
    parts = make(plan(GUIDE, GUIDE), grade(2, rejected=[no]), draft(2))
    result = ask("x", parts)
    assert "[2]" in parts.client.prompts[-1] and "[1]" not in parts.client.prompts[-1]
    assert result.trace.rejected[0].reason == "another place"


def test_a_calculation_becomes_evidence_for_the_writer(make):
    item = {"kind": "sum", "values": [
        {"label": "A", "evidence_id": 1, "number": "500", "unit": "yen"}] * 2}  # fmt: skip
    wrong = item | {
        "kind": "average",
        "values": [item["values"][0], item["values"][0] | {"number": "7"}],
    }
    parts = make(plan(GUIDE), grade(calculations=[item, wrong]), draft(2, text="Two cost ¥1,000."))
    result = ask("x", parts)
    assert result.evidence[2].text.endswith("= 1000 yen")
    assert "[1]" in parts.client.prompts[-1]  # the numbers behind it are shown too
    assert any("not calculated" in n for n in result.trace.notes)
    assert result.claims[0].text.endswith("(guide edited 2024-05-01)")


def test_a_limit_still_gives_an_answer_and_is_named(make):
    parts = make(plan(GUIDE), grade(1, retry=[GUIDE]), draft(1))
    result = ask("x", parts, Limits(ai_calls=3))
    assert result.claims and "3 AI calls" in result.trace.stopped_early


def test_the_web_limit_keeps_the_other_steps(make):
    parts = make(plan(WEB, WEB, GUIDE), grade(1, 2), draft(1, 2))
    result = ask("x", parts, Limits(web_searches=1))
    assert "1 web search" in result.trace.stopped_early
    assert [e.kind for e in result.evidence.values()] == ["web", "guide"]


def test_no_room_for_the_writer_gives_sources_but_no_answer(make):
    result = ask("x", make(plan(GUIDE), grade(1), BadReply("unusable")))
    assert result.claims == [] and result.declined and "written" in result.message
    assert result.evidence


def test_web_failure_still_answers_stable_parts(make):
    web = FakeWeb(ProviderError("tavily search failed (Timeout)."))
    result = ask("x", make(plan(WEB, GUIDE), grade(1), draft(1), web=web))
    assert result.claims and result.web_failed
    assert any("tavily search failed" in n for n in result.trace.notes)


@pytest.mark.parametrize("error", [BadReply("unusable"), QuotaExceeded("gemini")])
def test_failed_grading_gives_sources_but_no_answer(make, error):
    parts = make(plan(GUIDE), error)
    result = ask("x", parts)
    assert result.claims == [] and result.declined and "checked" in result.message
    assert list(result.evidence) == [1]
    assert "Draft" not in parts.client.schemas


def test_a_scored_run_raises_instead_of_answering_with_less(make):
    with pytest.raises(QuotaExceeded):
        ask("x", make(plan(GUIDE), QuotaExceeded("gemini"), strict=True))
    parts = make(plan(WEB), web=FakeWeb(QuotaExceeded("tavily")), strict=True)
    with pytest.raises(QuotaExceeded):
        ask("x", parts)
    assert parts.client.schemas == ["Plan"]


def test_no_evidence_is_a_decline_without_more_ai_calls(make):
    climate = GUIDE | {"source": "climate", "places": ["Kyotto"]}
    parts = make(plan(climate, kind="simple"))
    result = ask("x", parts)
    assert result.declined and "Kyotto" in result.message
    assert result.trace.ai_calls == 1


def test_a_decline_says_what_was_searched_for(make):
    def no(*ids):
        return grade(rejected=[{"evidence_id": i, "reason": "other"} for i in ids])

    parts = make(plan(GUIDE, GUIDE), no(1, 2), no(3))
    assert "Searched for: Kinkaku-ji price" in ask("x", parts).message
    assert ask("x", make(plan(GUIDE), no(1), no(2))).message.count("Kinkaku-ji") == 1


def test_online_tracing_is_off_even_when_the_computer_turns_it_on(make, monkeypatch):
    from langsmith import utils

    for name in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2"):
        monkeypatch.setenv(name, "true")
    utils.get_env_var.cache_clear()
    parts, seen = make(plan(GUIDE), grade(1), draft(1)), []
    real = parts.client.generate
    parts.client.generate = lambda *a, **k: seen.append(utils.tracing_is_enabled()) or real(*a, **k)
    try:
        assert utils.tracing_is_enabled()
        ask("x", parts)
    finally:
        utils.get_env_var.cache_clear()
    assert seen == [False, False, False]


def test_the_result_fits_the_baseline_format(make):
    claim = draft(2, text="It is open daily.", not_found=["the hours"])
    result = ask("How much?", make(plan(GUIDE, GUIDE), grade(2), claim)).as_baseline()
    assert (
        result.reply.answer
        == "It is open daily. (guide edited 2026-11-20) [2] Not found: the hours."
    )
    assert result.reply.citations == [2] and len(result.evidence) == 2
    assert (result.tokens, result.web_failed, result.model) == (330, False, "m")
    assert result.trace["plan"]["kind"] == "complex" and result.trace["ai_calls"] == 3


def test_a_decline_keeps_its_reason_in_the_baseline_format(make):
    parts = make(plan(kind="out_of_scope", message="Live prices are not covered."))
    reply = ask("x", parts).as_baseline().reply
    assert (reply.answer, reply.declined, reply.citations) == (
        "Live prices are not covered.", True, [])  # fmt: skip


def test_a_limit_before_grading_says_that_sources_were_found(make):
    result = ask("x", make(plan(GUIDE)), Limits(ai_calls=2))
    assert "could not be checked" in result.message and result.evidence
    assert "2 AI calls" in result.trace.stopped_early


def test_a_second_grading_keeps_what_was_useful_before(make):
    values = [{"label": "A", "evidence_id": 1, "number": "500", "unit": "yen"}] * 2
    item = {"kind": "sum", "values": values}
    parts = make(
        plan(GUIDE, GUIDE), grade(1, 2, retry=[GUIDE], calculations=[item]), grade(3), draft(4)
    )
    ask("x", parts)
    assert all(f"[{i}]" in parts.client.prompts[-1] for i in (1, 2, 3))
    assert "= 1000 yen" in parts.client.prompts[-1]


def test_a_later_rejection_still_removes_evidence(make):
    no = {"evidence_id": 1, "reason": "old"}
    parts = make(plan(GUIDE), grade(1, retry=[GUIDE]), grade(2, rejected=[no]), draft(2))
    ask("x", parts)
    assert "[1]" not in parts.client.prompts[-1]


def test_the_user_is_told_about_evidence_that_was_not_checked(make):
    parts = make(plan(GUIDE), grade(1, retry=[GUIDE]), BadReply("unusable"), draft(1))
    result = ask("x", parts)
    assert result.claims and any("unusable" in w for w in result.warnings)


def test_the_user_is_told_why_nothing_was_written_and_about_the_backup(make):
    parts = make(plan(GUIDE), grade(1), QuotaExceeded("gemini"))
    parts.backup = FakeClient(QuotaExceeded("backup"))
    result = ask("x", parts)
    assert result.declined and "written" in result.message
    assert any("backup model was used" in w for w in result.warnings)
    assert any("backup" in w and "was used" not in w for w in result.warnings)


NARA = GUIDE | {"question": "Nara deer park price", "places": ["Nara"]}


def test_evidence_that_was_not_rejected_reaches_the_writer(make):
    parts = make(plan(GUIDE, GUIDE), grade(1), draft(1))
    ask("x", parts)
    assert "[1]" in parts.client.prompts[-1] and "[2]" in parts.client.prompts[-1]


@pytest.mark.parametrize("kind", ["simple", "complex"])
def test_a_step_with_nothing_kept_is_searched_again_on_the_web(make, kind):
    no = {"evidence_id": 2, "reason": "another sight"}
    parts = make(plan(GUIDE, NARA, kind=kind), grade(1, rejected=[no]), grade(1, 3), draft(1, 3))
    result = ask("x", parts)
    assert len(parts.web.asked) == 1 and "Nara deer park price" in parts.web.asked[0]
    assert result.evidence[3].kind == "web" and result.claims


def test_a_web_retry_is_made_only_once(make):
    no = [{"evidence_id": i, "reason": "no"} for i in (1, 2)]
    parts = make(plan(GUIDE), grade(rejected=no[:1]), grade(rejected=no[1:]), draft())
    ask("x", parts)
    assert len(parts.web.asked) == 1


def test_opening_hours_are_also_looked_for_on_the_web(make):
    parts = make(plan(GUIDE | {"topic": "hours"}), grade(1, 2), draft(1))
    result = ask("x", parts)
    assert len(parts.web.asked) == 1 and {e.kind for e in result.evidence.values()} == {
        "guide",
        "web",
    }


def test_a_step_whose_question_was_answered_is_not_searched_again(make):
    parts = make(plan(GUIDE | {"topic": "hours"}), grade(1), draft(1))
    parts.index.passages = []  # only the web copy of the hours step finds something
    ask("x", parts)
    assert len(parts.web.asked) == 1


def test_an_open_web_search_is_not_repeated(make):
    parts = make(plan(WEB), grade(rejected=[{"evidence_id": 1, "reason": "no"}]), draft())
    ask("x", parts)
    assert len(parts.web.asked) == 1


def test_a_failed_web_search_is_not_tried_again(make):
    parts = make(plan(WEB), draft(), web=FakeWeb(error=ProviderError("down")))
    ask("x", parts)
    assert len(parts.web.asked) == 1


def test_a_wikivoyage_question_does_not_look_up_hours_on_the_web(make):
    parts = make(plan(GUIDE | {"topic": "hours"}), grade(1), draft(1))
    ask("According to Wikivoyage, when is it open?", parts)
    assert parts.web.asked == []


def test_the_hours_web_search_uses_the_official_sites_first(make):
    parts = make(plan(GUIDE | {"topic": "hours"}), grade(1, 2), draft(1))
    parts = replace(parts, official={"Japan": {"advice": ["japan.travel"]}})
    ask("x", parts)
    assert parts.web.domains[0] == ["japan.travel"]


def test_the_same_calculation_with_other_capitals_is_made_once(make):
    def item(label):
        value = {"label": label, "evidence_id": 1, "number": "500", "unit": "yen"}
        return {"kind": "sum", "values": [value, value]}

    first = grade(1, calculations=[item("Kinkaku-ji")], retry=[GUIDE])
    parts = make(plan(GUIDE), first, grade(1, 2, calculations=[item("kinkaku-ji")]), draft(1))
    result = ask("x", parts)
    assert [e.kind for e in result.evidence.values()].count("calculation") == 1


def test_stored_data_steps_are_never_searched_again_on_the_web(make):
    climate = {"question": "Kyoto rain", "source": "climate", "places": ["Kyoto"]}
    facts = {"question": "Japan plugs", "source": "facts", "places": ["Kyoto"]}
    no = [{"evidence_id": i, "reason": "no"} for i in range(1, 9)]
    parts = make(plan(climate, facts), grade(rejected=no), draft())
    ask("x", parts)
    assert parts.web.asked == []


def test_a_step_with_some_evidence_kept_is_not_searched_again(make):
    pages = [WebResult(url=f"https://mofa.go.jp/{n}", title="Page", content=f"Page {n}",
                       fetched_at=NOW) for n in (1, 2)]  # fmt: skip
    asked = []
    parts = make(plan(WEB), grade(2, rejected=[{"evidence_id": 1, "reason": "no"}]), draft(2),
                 web=lambda q, d: asked.append(q) or pages)  # fmt: skip
    ask("x", parts)
    assert len(asked) == 1


def test_a_step_stopped_by_a_limit_is_not_searched_again(make):
    parts = make(plan(GUIDE, WEB), grade(1), draft(1))
    result = ask("x", parts, Limits(web_searches=0))
    assert parts.web.asked == [] and result.trace.stopped_early


def verdicts(*labels):
    return Verdicts(verdicts=[{"claim": n, "label": label, "reason": f"reason {n}"}
                              for n, label in enumerate(labels, 1)])  # fmt: skip


def test_the_checker_counts_toward_the_limits(make):
    parts = make(plan(GUIDE), grade(1), draft(1), checker=FakeClient(verdicts("supported")))
    result = ask("x", parts)
    assert result.claims and result.trace.ai_calls == 4 and result.warnings == []


def test_a_saved_run_keeps_which_claims_were_disputed(make):
    parts = make(plan(GUIDE), grade(1), draft(1), checker=FakeClient(verdicts("disputed")))
    saved = ask("x", parts).as_baseline().trace
    assert [c["label"] for c in saved["disputed"]] == ["disputed"]


def test_a_failed_check_shows_sources_but_no_answer(make):
    broken = FakeClient(ProviderError("groq request failed (status 500)."))
    result = ask("x", make(plan(GUIDE), grade(1), draft(1), checker=broken))
    assert result.declined and result.message == NOT_CHECKED
    assert result.claims == [] and result.evidence


def test_a_failed_check_pauses_a_scored_run(make):
    broken = FakeClient(QuotaExceeded("groq", 3600))
    with pytest.raises(QuotaExceeded):
        ask("x", make(plan(GUIDE), grade(1), draft(1), checker=broken, strict=True))


def test_when_every_claim_is_unverified_the_answer_declines_with_a_reason(make):
    checker = FakeClient(verdicts("unverified"))
    result = ask("x", make(plan(GUIDE), grade(1), draft(1), checker=checker))
    assert result.declined and result.claims == []
    assert result.message == NOT_CONFIRMED  # not the checker's own note
    assert result.unverified[0].reason == "reason 1"  # shown under "Couldn't verify"
    assert result.trace.removed[0].reason == "reason 1"


def test_with_no_checker_the_answer_warns(make):
    result = ask("x", make(plan(GUIDE), grade(1), draft(1)))
    assert result.claims and result.warnings == ["Claims were not checked by a second model."]


def test_an_official_help_question_gets_the_fixed_message_and_the_emergency_numbers(make, store):
    from travel_agent.agent.plan import OFFICIAL_HELP
    from travel_agent.models import CountryFact

    store.replace_facts("Japan", [
        CountryFact(name="emergency_number", value="110 (police)", source_url="https://w/1",
                    retrieved_at=NOW),
        CountryFact(name="currency", value="yen", source_url="https://w/2", retrieved_at=NOW),
    ])  # fmt: skip
    parts = make(plan(kind="official_help"))
    result = ask("I was robbed in Kyoto, what do I do?", parts)
    assert result.declined and result.message.startswith(OFFICIAL_HELP)
    assert "Japan emergency number: 110 (police) [1]" in result.message
    assert [e.title for e in result.evidence.values()] == ["Japan: emergency number"]
    assert result.trace.ai_calls == 1 and parts.index.asked == [] and parts.web.asked == []


def test_each_finished_step_is_reported(make):
    steps = []
    parts = make(plan(GUIDE), grade(1), draft(1), checker=FakeClient(verdicts("supported")))
    ask("x", parts, progress=steps.append)
    assert steps == ["plan", "search", "grade", "calculate", "write", "check"]


def test_an_answer_with_an_entry_rule_says_to_confirm_it(make):
    from travel_agent.agent.graph import CONFIRM_ENTRY

    def web(query, domains):
        return [WebResult(url="https://mofa.go.jp/1", title="Visa", fetched_at=NOW,
                          content="1 December 2026: Indians need a visa.")]  # fmt: skip

    rule = draft(1, text="Indians need a visa.", topic="entry")
    step = WEB | {"topic": "entry"}
    checker = FakeClient(verdicts("supported"))
    result = ask("x", make(plan(step), grade(1), rule, web=web, checker=checker))
    assert result.claims and result.warnings == [CONFIRM_ENTRY]


def test_an_answer_says_when_the_entry_rules_it_looked_for_are_missing(make):
    from travel_agent.agent.graph import NO_ENTRY

    entry = WEB | {"topic": "entry"}
    price = draft(1, text="Kinkaku-ji costs ¥500.")
    result = ask("x", make(plan(GUIDE, entry), grade(1), price))
    assert result.claims and NO_ENTRY in result.warnings
    assert NO_ENTRY not in ask("x", make(plan(GUIDE), grade(1), price)).warnings
    declined = ask("x", make(plan(entry), grade(), draft(declined=True)))
    assert declined.declined and NO_ENTRY in declined.warnings


def test_an_answer_says_when_only_some_entry_rules_were_confirmed(make):
    from travel_agent.agent.graph import CONFIRM_ENTRY, SOME_ENTRY

    def web(query, domains):
        return [WebResult(url="https://mofa.go.jp/1", title="Visa", fetched_at=NOW,
                          content="1 December 2026: Indians need one.")]  # fmt: skip

    rules = draft(1, text="Indians need a visa.", topic="entry")
    rules.claims += draft(1, text="Nepal needs no visa.", topic="entry").claims
    checker = FakeClient(verdicts("supported", "unverified"))
    step = WEB | {"topic": "entry"}
    result = ask("x", make(plan(step), grade(1), rules, web=web, checker=checker))
    assert len(result.claims) == 1
    assert result.warnings == [CONFIRM_ENTRY, SOME_ENTRY]


def test_an_answer_about_a_basic_country_says_so(make):
    parts = make(plan(GUIDE | {"places": ["Peru"]}), grade(1), draft(1))
    parts.store.replace_guides("Peru", [make_guide("Peru", 9, "Peru", kind="country")])
    warning = "Basic coverage: only the country guide and key facts are stored for Peru."
    assert warning in ask("How much?", parts).warnings
    parts = make(plan(GUIDE), grade(1), draft(1))
    assert not [w for w in ask("How much?", parts).warnings if "Basic" in w]


@pytest.mark.parametrize(("question", "countries"), [
    ("I was robbed in Granada, Nicaragua", []),
    ("I was robbed in Granada", ["Spain"]),
    ("I was robbed in Granada, Spain", ["Spain"]),
    ("I come from Thailand and was robbed in Granada", ["Thailand", "Spain"]),
])  # fmt: skip
def test_emergency_numbers_are_never_those_of_another_country(store, question, countries):
    from travel_agent.agent.graph import emergency_numbers
    from travel_agent.models import CountryFact

    store.replace_guides("Nicaragua", [make_guide("Nicaragua", 11, "Nicaragua", kind="country")])
    for page, (country, town) in enumerate([("Spain", "Granada"), ("Thailand", "Bangkok")]):
        store.replace_guides(country, [
            make_guide(country, 20 + page, country, kind="country"),
            make_guide(town, 30 + page, country),
        ])  # fmt: skip
        store.replace_facts(country, [
            CountryFact(name="emergency_number", value="112", source_url="https://w",
                        retrieved_at=NOW),
        ])  # fmt: skip
    found = [e.title.split(":")[0] for e in emergency_numbers(question, store).values()]
    assert found == countries


def test_a_name_in_two_countries_explains_why_nothing_was_found(make):
    parts = make(plan(GUIDE | {"places": ["Springfield"], "source": "facts"}))
    for page, country in enumerate(["Canada", "Australia"]):
        guide = make_guide(f"Springfield ({country})", 40 + page, country)
        parts.store.replace_guides(country, [guide])
    assert "in more than one country" in ask("How much?", parts).message


class DatedWeb(FakeWeb):
    """The official site has one page. The open web has a newer one."""

    def __init__(self, official):
        super().__init__()
        self.official = official

    def __call__(self, query, domains):
        self.asked.append(domains)
        text = self.official if domains else "Since 1 March 2026 it costs ¥900."
        host = "mofa.go.jp" if domains else "news.example"
        return [WebResult(url=f"https://{host}/", title="Page", content=text, fetched_at=NOW)]


@pytest.mark.parametrize(
    "text, topic, searches",
    [
        ("From 1 October 2018 it costs ¥500.", "price", 2),
        ("From 1 October 2018 it is open.", "hours", 2),
        ("From 1 October 2018. Updated 3 May 2025.", "price", 1),  # one date is recent
        ("It costs ¥500.", "price", 1),  # no date says that it is old
        ("From 1 October 2018 it is needed.", "entry", 1),  # other sites cannot give entry rules
    ],
)
def test_an_old_official_price_is_also_looked_up_on_the_open_web(make, text, topic, searches):
    web = DatedWeb(text)
    parts = make(
        plan(WEB | {"topic": topic}, kind="simple"), grade(1), grade(1, 2),
        draft(1), web=web,
    )  # fmt: skip
    parts.official["Japan"]["price"] = ["mofa.go.jp"]
    if searches == 1:
        del parts.client.replies[2]
    result = ask("x", parts)
    assert len(web.asked) == searches and web.asked[0] == ["mofa.go.jp"]
    assert web.asked[1:] == [[]] * (searches - 1) and len(result.evidence) == searches
