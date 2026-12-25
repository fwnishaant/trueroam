from datetime import date

import pytest

from travel_agent.agent.budget import Budget, Caller, LimitReached, Limits
from travel_agent.agent.check import Verdicts
from travel_agent.guides.material import PARTS_GUIDE, PARTS_MANUAL, Material
from travel_agent.guides.write import (
    MAX_WAIT_S,
    MAX_WAITS,
    GuideDraft,
    Waiting,
    WrittenGuide,
    working_time,
    write_guide,
)
from travel_agent.providers.llm import LLMReply, QuotaExceeded
from travel_agent.retrieval.lookup import Evidence

TODAY = date(2026, 12, 21)


def page(title, text):
    return Evidence(kind="guide", title=f"Kyoto > {title}", text=text, source_url="https://g",
                    as_of=date(2026, 11, 1))  # fmt: skip


def material(**parts):
    empty = {p: [] for p in [*PARTS_GUIDE, *PARTS_MANUAL]}
    return Material(place="Kyoto", country="Japan", kind="place", parts=empty | parts,
                    limited=False)  # fmt: skip


KYOTO = material(
    overview=[page("Understand", "Kyoto was the capital for over 1,000 years.")],
    sights=[page("See", "Kinkaku-ji is the Golden Pavilion.")],
    arrival=[page("Get in", "The Shinkansen from Tokyo takes 2 hours 15 minutes.")],
)


def claim(part, text, *ids, topic="other"):
    return {"part": part, "text": text, "evidence_ids": list(ids), "topic": topic}


class FakeClient:
    model = "fake"

    def __init__(self, *replies):
        self.replies, self.prompts = list(replies), []

    def generate(self, prompt, *, system="", schema=None):
        self.prompts.append(prompt)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return LLMReply(text="x", parsed=reply, provider="fake", model="fake", input_tokens=100,
                        output_tokens=10, latency_ms=1)  # fmt: skip


def all_supported(n):
    return Verdicts(verdicts=[{"claim": i, "label": "supported", "reason": "ok"}
                              for i in range(1, n + 1)])  # fmt: skip


CAPITAL = "Kyoto was the capital for over 1,000 years."
TRAIN = "The Shinkansen from Tokyo takes 2 hours 15 minutes."
GUIDE = GuideDraft(claims=[claim("overview", CAPITAL, 1),
                           claim("sights", "Kinkaku-ji is the Golden Pavilion.", 2)])  # fmt: skip
PLAN_TRIP = "Plan the Shinkansen trip from Tokyo."
MANUAL = GuideDraft(claims=[claim("arrival", TRAIN, 3), claim("checklist", PLAN_TRIP, 3)])
NOTHING = GuideDraft(claims=[])  # also the reply when a skipped part is asked for again
ENOUGH = Limits(ai_calls=12, tokens=80_000, seconds=900)


def run(writer, checker, m=KYOTO, limits=ENOUGH):
    budget = Budget(limits)
    caller = Caller(writer, None, budget, lambda s: None)
    check = Caller(checker, None, budget, lambda s: None) if checker else None
    return write_guide(m, caller, check, TODAY)


def section(guide, part):
    return next(s for s in guide.sections if s.part == part)


def test_a_guide_is_written_in_two_calls_and_checked():
    writer, checker = FakeClient(GUIDE, MANUAL), FakeClient(all_supported(4))
    guide = run(writer, checker)
    assert len(writer.prompts) == 2 and len(checker.prompts) == 1
    assert "Kinkaku-ji" in writer.prompts[0] and "Shinkansen" not in writer.prompts[0]
    assert "Shinkansen" in writer.prompts[1]
    assert [c.text for c in section(guide, "sights").claims] == [
        "Kinkaku-ji is the Golden Pavilion."
    ]
    assert guide.evidence[3].title == "Kyoto > Get in" and guide.checker == "fake"


def test_a_part_with_no_evidence_is_not_available_without_an_ai_call():
    only_overview = material(overview=KYOTO.parts["overview"])
    writer = FakeClient(GuideDraft(claims=[claim("overview", "Kyoto was the capital.", 1)]))
    guide = run(writer, FakeClient(all_supported(1)), only_overview)
    assert len(writer.prompts) == 1  # no manual call: no manual part has evidence
    assert section(guide, "entry").not_available and section(guide, "food").not_available
    assert not section(guide, "overview").not_available


def test_a_claim_filed_under_the_wrong_part_moves_to_its_evidence_part():
    wrong = GuideDraft(claims=[claim("food", "Kinkaku-ji is the Golden Pavilion.", 2)])
    guide = run(FakeClient(wrong, NOTHING, MANUAL), FakeClient(all_supported(3)))
    assert section(guide, "food").claims == []
    moved = [c.text for c in section(guide, "sights").claims]
    assert moved == ["Kinkaku-ji is the Golden Pavilion."]


def test_a_claim_citing_two_parts_evidence_is_removed():
    text = "Kyoto was the capital, and Kinkaku-ji is gold."
    mixed = GuideDraft(claims=[claim("food", text, 1, 2)])
    guide = run(FakeClient(mixed, MANUAL), FakeClient(all_supported(2)))
    assert guide.unverified[0].reason == "It cites evidence from another part of the guide."


def test_the_checklist_may_cite_any_manual_part():
    guide = run(FakeClient(GUIDE, MANUAL), FakeClient(all_supported(4)))
    assert [c.evidence_ids for c in section(guide, "checklist").claims] == [[3]]


def test_unverified_guide_claims_are_listed_not_shown():
    verdicts = Verdicts(verdicts=[
        {"claim": 1, "label": "supported", "reason": "ok"},
        {"claim": 2, "label": "unverified", "reason": "not stated"},
        {"claim": 3, "label": "supported", "reason": "ok"},
        {"claim": 4, "label": "supported", "reason": "ok"}])  # fmt: skip
    guide = run(FakeClient(GUIDE, MANUAL), FakeClient(verdicts))
    assert section(guide, "sights").claims == []
    assert [r.reason for r in guide.unverified] == ["not stated"]


def test_a_number_not_in_the_evidence_is_removed_by_the_rules():
    bad = GuideDraft(claims=[claim("overview", "Kyoto was the capital for 900 years.", 1)])
    guide = run(FakeClient(bad, NOTHING, MANUAL), FakeClient(all_supported(2)))
    assert section(guide, "overview").claims == [] and "900" in guide.unverified[0].reason


def test_a_limit_stops_the_guide():
    with pytest.raises(LimitReached):
        run(FakeClient(GUIDE, MANUAL), FakeClient(all_supported(4)), limits=Limits(ai_calls=2))


def test_entry_rules_are_never_written_into_any_part():
    visa = page("Get in", "Citizens of many countries can enter without a visa for up to 90 days.")
    m = material(arrival=[visa], overview=KYOTO.parts["overview"])
    free = "Citizens of many countries can enter Japan without a visa for up to 90 days."
    permit = "Many visitors can get entry permission on arrival for 90 days."
    manual = GuideDraft(claims=[claim("arrival", free, 2),
                                claim("checklist", permit, 2, topic="entry")])  # fmt: skip
    guide = run(FakeClient(GuideDraft(claims=[claim("overview", CAPITAL, 1)]), manual),
                FakeClient(all_supported(1)), m)  # fmt: skip
    assert section(guide, "arrival").claims == [] and section(guide, "checklist").claims == []
    assert guide.unverified == [] and guide.entry_left_out == 2  # old rules are never shown


def test_the_visa_card_brand_is_not_an_entry_rule():
    from travel_agent.agent.write import ENTRY_WORDS

    assert not ENTRY_WORDS.search("Aeon Bank charges no fee for any Visa or MasterCard withdrawal.")
    assert not ENTRY_WORDS.search("Shops take Visa cards and Visa debit.")
    assert not ENTRY_WORDS.search("Visa, MasterCard accepted.")
    assert ENTRY_WORDS.search("No visa is needed for 90 days.")
    assert ENTRY_WORDS.search("You need a visa and a passport.")


def test_a_removed_claim_keeps_its_part_when_saved():
    bad = GuideDraft(claims=[claim("overview", "Kyoto was the capital for 900 years.", 1)])
    saved = run(FakeClient(bad, NOTHING, NOTHING, NOTHING), None).model_dump_json()
    assert WrittenGuide.model_validate_json(saved).unverified[0].part == "overview"


@pytest.mark.parametrize(
    ("text", "ended"),
    [
        ("Wear dark colours during the mourning period until October 2026.", True),
        ("The hall is closed until 2025.", True),
        ("The hall is closed until 20 December 2026.", True),
        ("The hall is closed until December 2026.", False),
        ("The hall is closed until 2027.", False),
        ("The bus runs until 22:00.", False),
        ("Kyoto was the capital until 1868.", False),
    ],
)
def test_a_claim_about_something_that_has_ended_is_removed(text, ended):
    # The source words it so that the notice is not recognised there, only in the claim.
    m = material(overview=[page("Understand", text.replace("until", "up to"))])
    draft = GuideDraft(claims=[claim("overview", text, 1)])
    guide = run(FakeClient(draft), None, m)
    assert bool(guide.unverified) is ended
    if ended:
        assert guide.unverified[0].reason == "It speaks of something that has already ended."


def fact(name, value):
    return Evidence(kind="fact", title=f"India: {name}", text=f"India {name}: {value}",
                    source_url="https://w", as_of=date(2026, 12, 15))  # fmt: skip


def test_country_facts_are_written_in_full_by_code_not_by_the_ai():
    m = material(connect=[page("Connect", "Cafés have Wi-Fi."), fact("plug type", "Europlug"),
                          fact("plug type", "BS 546")],
                 emergency=[fact("emergency number", "112 (police)"),
                            fact("emergency number", "102 (ambulance)")])  # fmt: skip
    writer = FakeClient(GuideDraft(claims=[claim("connect", "Cafés have Wi-Fi.", 1)]))
    checker = FakeClient(all_supported(1))
    guide = run(writer, checker, m)
    assert [(c.text, c.evidence_ids) for c in section(guide, "connect").claims] == [
        ("India plug type: Europlug, BS 546.", [2, 3]), ("Cafés have Wi-Fi.", [1])]  # fmt: skip
    assert [c.text for c in section(guide, "emergency").claims] == [
        "India emergency number: 112 (police), 102 (ambulance)."
    ]
    assert "Europlug" not in writer.prompts[0] and "- emergency" not in writer.prompts[0]


def test_an_old_notice_never_reaches_the_writer():
    notice = "Mourning lasts until October 2026. At temples, dark colours are expected."
    m = material(customs=[page("Respect", notice), page("Dress", f"{notice}\nTake off shoes.")])
    writer = FakeClient(NOTHING, NOTHING)
    guide = run(writer, None, m)
    assert "dark colours" not in writer.prompts[0] and "Take off shoes." in writer.prompts[0]
    assert len(guide.evidence) == 1


@pytest.mark.parametrize("text", ["The bus costs 110 baht.", "A ride is ₹40.", "Entry is 500 yen."])
def test_a_claim_with_an_amount_of_money_gets_its_date_whatever_its_topic(text):
    draft = GuideDraft(claims=[claim("overview", text, 1)])
    guide = run(FakeClient(draft), None, material(overview=[page("Understand", text)]))
    assert section(guide, "overview").claims[0].text == f"{text} (guide edited 2026-11-01)"


def test_a_train_claim_labelled_entry_is_kept_unless_its_source_speaks_of_the_border():
    manual = GuideDraft(claims=[claim("arrival", TRAIN, 3, topic="entry")])
    guide = run(FakeClient(GUIDE, manual), FakeClient(all_supported(3)))
    assert [c.text for c in section(guide, "arrival").claims] == [TRAIN]
    assert guide.entry_left_out == 0
    stay = "The stay of most visitors is limited to 90 days."
    border = page("Get in", f"Show your passport on arrival. {stay}")
    m = material(overview=KYOTO.parts["overview"], arrival=[border])
    drafts = [GuideDraft(claims=[claim("overview", CAPITAL, 1)]),
              GuideDraft(claims=[claim("arrival", stay, 2, topic="entry")])]  # fmt: skip
    guide = run(FakeClient(*drafts), FakeClient(all_supported(1)), m)
    assert section(guide, "arrival").claims == [] and guide.entry_left_out == 1


def test_a_part_the_writer_skipped_is_asked_for_once_more():
    metro = "The subway has two lines."
    m = material(**{p: KYOTO.parts[p] for p in ("overview", "arrival")},
                 getting_around=[page("Get around", metro)])  # fmt: skip
    overview = GuideDraft(claims=[claim("overview", CAPITAL, 1)])
    first = GuideDraft(claims=[claim("arrival", TRAIN, 2),
                               claim("checklist", "Plan your subway trips.", 3)])  # fmt: skip
    writer = FakeClient(overview, first, GuideDraft(claims=[claim("getting_around", metro, 3)]))
    guide = run(writer, FakeClient(all_supported(4)), m)
    assert [c.text for c in section(guide, "getting_around").claims] == [metro]
    assert metro in writer.prompts[2] and TRAIN not in writer.prompts[2]
    writer = FakeClient(overview, first, GuideDraft(claims=[]))  # still nothing: left empty
    guide = run(writer, FakeClient(all_supported(3)), m)
    assert section(guide, "getting_around").not_available and len(writer.prompts) == 3


def test_an_arrival_card_is_an_entry_rule_whatever_its_topic():
    card = "Foreigners need to fill in a Digital Arrival Card online."
    draft = GuideDraft(claims=[claim("arrival", card, 1)])
    guide = run(FakeClient(draft), None, material(arrival=[page("Get in", card)]))
    assert section(guide, "arrival").claims == [] and guide.entry_left_out == 1


class LimitedClient:
    """Refuses with these waits before it answers."""

    model = "m"

    def __init__(self, *waits):
        self.waits, self.asked = list(waits), 0

    def generate(self, prompt, *, system="", schema=None):
        self.asked += 1
        if self.waits:
            raise QuotaExceeded("groq", self.waits.pop(0))
        return "reply"


def test_a_guide_run_waits_out_a_limit_and_asks_only_that_call_again():
    slept, client = [], LimitedClient(96, 400)
    waiting = Waiting(client, slept.append)
    assert waiting.generate("x") == "reply" and waiting.model == "m"
    assert slept == [101, 405] and waiting.waited_s == 506 and client.asked == 3


@pytest.mark.parametrize("waits", [[None], [MAX_WAIT_S + 1], [60] * 50])
def test_a_limit_without_a_short_wait_still_stops_the_run(waits):
    client = LimitedClient(*waits)
    with pytest.raises(QuotaExceeded):
        Waiting(client, lambda seconds: None).generate("x")
    assert client.asked <= MAX_WAITS + 1


def test_time_spent_waiting_is_not_counted_against_a_guide():
    now = [0.0]

    def sleep(seconds):
        now[0] += seconds

    waiting = Waiting(LimitedClient(1000), sleep)
    clock = working_time(waiting, object(), clock=lambda: now[0])
    waiting.generate("x")
    assert now[0] == 1005 and clock() == 0
