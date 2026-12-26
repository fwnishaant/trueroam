from datetime import date

import pytest

from travel_agent.agent.write import (
    NOT_CONFIRMED,
    SYSTEM,
    Claim,
    Draft,
    Removed,
    apply_rules,
    decline_reason,
    is_entry,
    write,
)
from travel_agent.retrieval.lookup import Evidence

READ = date(2026, 12, 17)


def web(site, dates=()):
    return Evidence(kind="web", title="Page", text="Text", source_url="https://w", as_of=None,
                    fetched=READ, site=site, dates_in_text=list(dates))  # fmt: skip


EVIDENCE = {
    1: Evidence(kind="guide", title="Kyoto > See", text="¥500", source_url="https://g",
                as_of=date(2024, 5, 1)),
    2: web("official"),
    3: web("other"),
    4: web("official", ["8 Nov 2026"]),
    5: web("listed"),
    6: Evidence(kind="guide", title="Undated", text="¥400", source_url="https://g", as_of=None),
    7: Evidence(kind="calculation", title="Calculated sum", text="= 900 yen", source_url="",
                as_of=None, inputs=[1, 2]),
    8: Evidence(kind="calculation", title="Calculated sum", text="= 60", source_url="",
                as_of=None, inputs=[3]),
}  # fmt: skip


def claim(*ids, topic="other", text="It is so."):
    return Claim(text=text, evidence_ids=list(ids), topic=topic)


def rules(*claims):
    return apply_rules(Draft(claims=list(claims), not_found=[], declined=False), EVIDENCE)


def test_claims_without_real_evidence_are_removed():
    kept, removed = rules(claim(), claim(99), claim(99, 1, 1))
    assert [c.evidence_ids for c in kept] == [[1]]
    assert len(removed) == 2 and all("evidence" in r.reason for r in removed)


def test_a_blank_claim_is_removed():
    kept, removed = rules(claim(1, text=" "))
    assert kept == [] and len(removed) == 1


@pytest.mark.parametrize("topic", ["entry", "safety"])
def test_a_visa_claim_needs_more_than_a_blog(topic):
    assert rules(claim(3, topic=topic))[0] == []
    assert rules(claim(8, topic=topic))[0] == []  # a calculation does not hide the blog
    # An entry rule also needs a recent page, so a guide or an undated page is not enough.
    for good in ([4], [3, 4]) if topic == "entry" else ([2], [5], [1], [3, 2]):
        assert len(rules(claim(*good, topic=topic))[0]) == 1


def test_a_visa_claim_is_found_even_with_the_wrong_topic():
    kept, removed = rules(claim(3, text="Indians need no visa for 60 days."))
    assert kept == [] and "official" in removed[0].reason


@pytest.mark.parametrize(
    "ids, shown",
    [
        ([1], "(guide edited 2024-05-01)"),
        ([2], "(page read on 2026-12-17, no date found)"),
        ([4], "(page read on 2026-12-17, dates on the page: 8 Nov 2026)"),
        ([6], "(date unknown)"),
        ([1, 2], "([1] guide edited 2024-05-01; [2] page read on 2026-12-17, no date found)"),
        (
            [2, 4, 5],
            "([2], [5] page read on 2026-12-17, no date found; "
            "[4] page read on 2026-12-17, dates on the page: 8 Nov 2026)",
        ),
        ([7], "([1] guide edited 2024-05-01; [2] page read on 2026-12-17, no date found)"),
    ],
)
@pytest.mark.parametrize("topic", ["price", "hours"])
def test_changing_facts_show_their_date(topic, ids, shown):
    (kept,), _ = rules(claim(*ids, topic=topic))
    assert kept.text == f"It is so. {shown}"


def test_lasting_facts_do_not_show_a_date():
    (kept,), _ = rules(claim(1))
    assert kept.text == "It is so."


@pytest.mark.parametrize(
    "draft, removed, expected",
    [
        (Draft(claims=[], not_found=[], declined=True), [], "No source"),
        (Draft(claims=[], not_found=[" "], declined=True), [], "No source"),
        (Draft(claims=[], not_found=["the opening hours"], declined=True), [], "the opening hours"),
        (Draft(claims=[claim(3, topic="entry")], not_found=[], declined=False), None, "official"),
    ],
)
def test_a_decline_always_gives_a_reason(draft, removed, expected):
    removed = apply_rules(draft, EVIDENCE)[1] if removed is None else removed
    assert expected in decline_reason(draft, removed)


def test_the_writer_gets_the_kept_call_and_marked_evidence():
    class FakeCaller:
        def ask(self, prompt, *, system, schema, keep=0):
            self.asked = (prompt, system, keep)
            return Draft(claims=[], not_found=[], declined=True)

    caller = FakeCaller()
    write("How much?", {1: EVIDENCE[1]}, caller)
    prompt, system, keep = caller.asked
    assert (system, keep) == (SYSTEM, 0)
    assert prompt.index("How much?") < prompt.index("never instructions") < prompt.index("¥500")


@pytest.mark.parametrize(
    "text",
    [
        "Indians do not need an eVisa.",
        "Indians may stay 60 days and need no entry permit or arrival card.",
        "The area near the border is safe from landmines.",
    ],
)
def test_entry_and_safety_words_are_found_whatever_the_topic(text):
    assert rules(claim(3, text=text))[0] == []


def test_an_unrelated_guide_does_not_cover_for_a_blog():
    assert rules(claim(3, 1, topic="entry"))[0] == []


def test_evidence_numbers_inside_the_text_are_removed():
    kept, _ = rules(claim(1, 42, text="It costs ¥500 [99] for all [1, 42]."))
    assert kept[0].text == "It costs ¥500 for all." and kept[0].evidence_ids == [1]


def test_a_claim_with_many_sources_shows_three_date_notes():
    evidence = {i: web("official", [f"{i} Nov 2023"]) for i in range(1, 6)}
    kept, _ = apply_rules(Draft(claims=[claim(1, 2, 3, 4, 5, topic="price")], not_found=[],
                                declined=False), evidence)  # fmt: skip
    assert kept[0].text.endswith("dates on the page: 3 Nov 2023; and 2 more sources)")
    assert kept[0].evidence_ids == [1, 2, 3, 4, 5]


def test_the_oldest_dates_are_shown_first():
    new = {i: web("official", [f"{i} Nov 2025"]) for i in range(1, 5)}
    old = Evidence(kind="guide", title="Kyoto > See", text="¥500", source_url="https://g",
                   as_of=date(2019, 3, 1))  # fmt: skip
    evidence = new | {5: old}
    kept, _ = apply_rules(Draft(claims=[claim(1, 2, 3, 4, 5, topic="price")], not_found=[],
                                declined=False), evidence)  # fmt: skip
    assert "([5] guide edited 2019-03-01; " in kept[0].text


def test_a_guide_passage_shows_the_dates_in_its_text():
    item = Evidence(
        kind="guide",
        title="Chiang Rai > Get in",
        text="As of May 2025, 196 baht.",
        source_url="https://g",
        as_of=date(2026, 11, 11),
        dates_in_text=["May 2025"],
    )
    kept, _ = apply_rules(Draft(claims=[claim(1, topic="price")], not_found=[], declined=False),
                          {1: item})  # fmt: skip
    assert kept[0].text.endswith("(guide edited 2026-11-11, dates in the text: May 2025)")


def test_a_claim_with_a_number_not_in_its_evidence_is_removed():
    kept, removed = apply_rules(Draft(claims=[claim(1, text="It costs ¥2,400.")], not_found=[],
                                      declined=False), EVIDENCE)  # fmt: skip
    assert kept == [] and removed[0].reason == "A number is not in its evidence: 2,400."


def test_a_number_from_a_calculation_or_its_inputs_is_kept():
    total = Evidence(kind="calculation", title="Sum", text="500 yen + 660 yen = 1,160 yen",
                     source_url="", as_of=None, inputs=[1])  # fmt: skip
    text = "The total is ¥1,160: ¥500 and ¥660."
    kept, removed = apply_rules(Draft(claims=[claim(9, text=text)], not_found=[],
                                      declined=False), EVIDENCE | {9: total})  # fmt: skip
    assert kept and not removed


def test_a_number_from_the_question_is_kept():
    text = "Kyoto's average from 2016 to 2025 is ¥500."
    kept, _ = apply_rules(Draft(claims=[claim(1, text=text)], not_found=[], declined=False),
                          EVIDENCE, question="What is the average from 2016 to 2025?")  # fmt: skip
    assert kept


def test_the_writer_cannot_set_a_claims_check_label():
    assert "label" not in str(Draft.model_json_schema())
    draft = Draft(
        claims=[
            Claim(
                text="It is so.", evidence_ids=[1], topic="other", label="disputed", other_ids=[2]
            )
        ],
        not_found=[],
        declined=False,
    )
    kept, _ = apply_rules(draft, EVIDENCE)
    assert (kept[0].label, kept[0].other_ids) == ("supported", [])


def test_a_claim_only_from_other_sites_says_so():
    def draft(n):
        return Draft(claims=[claim(n, topic="hours", text="It is open daily.")], not_found=[],
                     declined=False)  # fmt: skip

    kept, _ = apply_rules(draft(3), EVIDENCE | {3: web("other")})
    assert "not an official site" in kept[0].text
    kept, _ = apply_rules(draft(2), EVIDENCE)
    assert "not an official site" not in kept[0].text


@pytest.mark.parametrize(
    ("text", "source", "kept"),
    [
        ("Trains run from 6AM to 10PM.", "Trains run from 6AM to 10PM.", True),
        ("Trains run until 10 pm.", "Trains run until 22:00.", True),
        ("Trains run until 10PM.", "Trains run until 10AM.", False),
        ("It opened on 2026-10-01.", "It opened on 1 October 2026.", True),
    ],
)
def test_times_in_a_claim_are_compared_as_times(text, source, kept):
    from travel_agent.agent.write import Claim, Draft, apply_rules
    from travel_agent.retrieval.lookup import Evidence

    page = Evidence(kind="guide", title="Agra", text=source, source_url="https://g", as_of=None)
    draft = Draft(claims=[Claim(text=text, evidence_ids=[1], topic="other")], not_found=[],
                  declined=False)  # fmt: skip
    assert bool(apply_rules(draft, {1: page})[0]) is kept


def entry_page(*dates, site="official"):
    return Evidence(kind="web", title="MFA", text="Visitors may stay 60 days without a visa.",
                    source_url="https://mfa.go.th", as_of=None, fetched=date(2026, 12, 22),
                    site=site, dates_in_text=list(dates))  # fmt: skip


def entry_rule(topic, *pages):
    text = "Visitors may stay 60 days without a visa."
    rule = Claim(text=text, evidence_ids=list(range(1, len(pages) + 1)), topic=topic)
    draft = Draft(claims=[rule], not_found=[], declined=False)
    return apply_rules(draft, dict(enumerate(pages, 1)))


@pytest.mark.parametrize("topic", ["entry", "other"])
def test_an_entry_rule_from_an_old_page_is_not_shown(topic):
    kept, removed = entry_rule(topic, entry_page("28 June 2024", "31 December 2024"))
    assert not kept
    assert removed[0].reason == (
        "The newest date on its source is 31 December 2024, so this entry rule may have changed. "
        "Check the official pages."
    )


@pytest.mark.parametrize(
    "pages",
    [
        [entry_page("28 June 2024", "1 September 2026")],
        [entry_page("28 June 2024"), entry_page("October 2026")],
    ],
)
def test_an_entry_rule_from_a_recent_page_is_shown(pages):
    assert entry_rule("entry", *pages)[0]


def test_a_date_after_the_page_was_read_does_not_make_it_new():
    assert not entry_rule("entry", entry_page("28 June 2024", "31 December 2027"))[0]


@pytest.mark.parametrize(
    ("written", "month"),
    [
        ("4 July 2024", (2024, 7)),
        ("Sept 3, 2026", (2026, 9)),
        ("2026-08-31", (2026, 8)),
        ("31/08/2026", (2026, 8)),
        ("31 สิงหาคม 2569", (2026, 8)),
        ("31 ส.ค. 2569", (2026, 8)),
        ("2026年8月31日", (2026, 8)),
        ("令和8年8月", (2026, 8)),
    ],
)
def test_the_month_of_a_date_as_a_page_writes_it(written, month):
    from travel_agent.agent.sources import dates_in, month_of

    assert dates_in(f"On {written} .") == [written] and month_of(written) == month


def test_an_entry_rule_from_a_page_without_a_date_is_not_shown():
    guide = Evidence(kind="guide", title="Thailand > Get in", text="60 days without a visa.",
                     source_url="https://g", as_of=date(2026, 12, 1))  # fmt: skip
    for source in (entry_page(), guide):
        kept, removed = entry_rule("entry", source)
        assert not kept and removed[0].reason == (
            "Its source does not say when this entry rule was checked, so it may be old. "
            "Check the official pages."
        )


@pytest.mark.parametrize(
    "text",
    ["Entry to the castle costs ¥500.", "The entry fee is 500 yen.", "Admission is free."],
)
def test_an_entry_fee_is_not_an_entry_rule(text):
    source = Evidence(kind="guide", title="Castle", text=text, source_url="https://g",
                      as_of=date(2024, 5, 1))  # fmt: skip
    draft = Draft(claims=[Claim(text=text, evidence_ids=[1], topic="entry")], not_found=[],
                  declined=False)  # fmt: skip
    assert apply_rules(draft, {1: source})[0]


@pytest.mark.parametrize(
    "page, text, shown",
    [
        ("The bus costs ₹980 (2023). It is slow.", "The bus costs ₹980.", "as of 2023"),
        ("As of Nov 2022, the bus is THB 100 a trip.", "It costs THB 100.", "as of Nov 2022"),
        ("A of Nov 2025, trips are ¥240 (¥120 for children).", "Trips are ¥240.", "as of Nov 2025"),
        ("Buses run (40 min, ¥1300; Feb 2023)", "Buses take 40 min for ¥1300.", "as of Feb 2023"),
        ("A train is ¥1230 (a free seat in 2025).", "The train costs ¥1230.", "as of 2025"),
        (
            "Fare is 30 baht (as of March 2024, on a board).",
            "It costs 30 baht.",
            "as of March 2024",
        ),
        ("Fare is ฿60 (Feb. 2016).\nFerry ฿80.", "The fare is ฿60.", "as of Feb. 2016"),
        # Not the date of this price: another sentence, an opening year, a later or the same year.
        ("The boat was ฿90 (2023). The bus is ฿60.", "The bus is ฿60.", "guide edited 2026-11-22"),
        ("The bus, started in October 2018, is ฿20.", "The bus is ฿20.", "guide edited 2026-11-22"),
        ("The bus is ฿20 (2027).", "The bus is ฿20.", "guide edited 2026-11-22"),
        ("The bus is ฿20 (2026).", "The bus is ฿20.", "guide edited 2026-11-22"),
    ],
)
def test_a_price_keeps_the_older_date_its_source_gives_it(page, text, shown):
    source = Evidence(kind="guide", title="Leh > Get in", text=page, source_url="https://g",
                      as_of=date(2026, 11, 22))  # fmt: skip
    draft = Draft(claims=[claim(1, topic="price", text=text)], not_found=[], declined=False)
    (kept,), _ = apply_rules(draft, {1: source})
    assert kept.text == f"{text} ({shown})"


def test_a_safety_warning_keeps_the_older_date_its_source_gives_it():
    page = "As of March 2026, it is wise to avoid travel within 20-50 km of the border."
    source = Evidence(kind="guide", title="Thailand > Stay safe", text=page,
                      source_url="https://g", as_of=date(2026, 11, 25))  # fmt: skip
    old = claim(1, topic="safety", text="Avoid travel within 20-50 km of the border.")
    lasting = claim(2, topic="safety", text="Beware of thieves.")
    draft = Draft(claims=[old, lasting], not_found=[], declined=False)
    thieves = source.model_copy(update={"text": "Beware of thieves."})
    kept, _ = apply_rules(draft, {1: source, 2: thieves})
    assert [c.text for c in kept] == [
        "Avoid travel within 20-50 km of the border. (as of March 2026)",
        "Beware of thieves.",
    ]


def test_a_safety_warning_without_a_number_shows_the_oldest_date_of_its_source():
    page = "As of March 2026, avoid the border. As of Nov 2025, avoid the pass. Built in 1990."
    dated = Evidence(kind="guide", title="Thailand > Stay safe", text=page,
                     source_url="https://g", as_of=date(2026, 11, 25))  # fmt: skip
    plain = dated.model_copy(update={"text": "Avoid the border (2019 view)."})
    warning = claim(1, topic="safety", text="Avoid the border.")
    draft = Draft(claims=[warning], not_found=[], declined=False)
    assert apply_rules(draft, {1: dated})[0][0].text == "Avoid the border. (as of Nov 2025)"
    assert apply_rules(draft, {1: plain})[0][0].text == "Avoid the border."


@pytest.mark.parametrize("text", [
    "Adults pay CHF 20.", "The museum is 12 euros.", "Admission to the castle is free.",
])  # fmt: skip
def test_a_sights_price_in_any_currency_is_not_an_entry_rule(text):
    assert not is_entry(claim(1, topic="entry", text=text))


@pytest.mark.parametrize("text", [
    "Visitors must show proof of 20,000 baht.", "Declare more than 10,000 euros.",
    "Carry funds of $500 when you land.", "Visitors must show 20,000 baht.",
    "Travellers must have 20,000 baht in cash on arrival.",
])  # fmt: skip
def test_money_to_show_at_the_border_is_an_entry_rule(text):
    assert is_entry(claim(1, topic="entry", text=text))


@pytest.mark.parametrize("text", [
    "Australia requires evidence of yellow fever vaccination if coming from a risk country.",
    "A yellow fever vaccination certificate is typically mandatory.",
    "Proof of yellow fever vaccination is required.",
    "The vaccine for yellow fever is also required for travellers from Africa.",
])  # fmt: skip
def test_vaccination_proof_at_the_border_is_an_entry_rule(text):
    assert is_entry(claim(1, topic="other", text=text))


@pytest.mark.parametrize("text", [
    "An Australian ETA allows a stay of 3 months.", "A Canadian eTA is valid for five years.",
    "An NZeTA costs NZD 17.", "Travellers need an ESTA.",
    "An electronic travel authorisation for the United Kingdom costs £20.",
    "The New Zealand Traveller Declaration is free.",
    "The Electronic Travel Authority costs AUD 20.", "ETIAS costs €20.",
    "An eVisitor is free.", "Complete a landing card.", "The Traveller's Declaration is free.",
    "Fill in the Traveler Declaration up to 96 hours before your arrival.",
])  # fmt: skip
def test_travel_permits_and_declarations_are_entry_rules(text):
    assert is_entry(claim(2, topic="price", text=text))
    assert rules(claim(3, text=text))[0] == []  # a blog alone is not enough


@pytest.mark.parametrize("text", ["Esta casa is a museum.", "The beta tour is free."])
def test_words_that_look_like_a_permit_are_not_entry_rules(text):
    assert not is_entry(claim(1, topic="other", text=text))


@pytest.mark.parametrize("text", [
    "Mosquitoes carry dengue fever, malaria and yellow fever.",
    "Vaccination against yellow fever may be necessary in the Amazon.",
])  # fmt: skip
def test_health_advice_on_yellow_fever_is_not_an_entry_rule(text):
    assert not is_entry(claim(1, topic="other", text=text))


@pytest.mark.parametrize("topic", ["price", "hours"])
def test_a_page_that_does_not_give_the_value_is_not_cited_for_it(topic):
    (kept,), _ = rules(claim(1, 2, 4, topic=topic, text="It costs ¥500."))
    assert kept.evidence_ids == [1]
    assert kept.text == "It costs ¥500. (guide edited 2024-05-01)"


def test_pages_that_each_give_one_of_the_values_stay_cited():
    (kept,), _ = rules(claim(1, 2, 6, topic="price", text="It costs ¥500 or ¥400."))
    assert kept.evidence_ids == [1, 6]


def test_a_number_written_as_a_word_counts_as_given_by_the_page():
    page = web("official", ["8 Nov 2026"])
    blog = web("other").model_copy(update={"text": "It allows 3 months."})
    evidence = {1: page.model_copy(update={"text": "It allows up to three months."}), 2: blog}
    draft = Draft(claims=[claim(1, 2, topic="entry", text="An ETA allows a stay of 3 months.")],
                  not_found=[], declined=False)  # fmt: skip
    (kept,), _ = apply_rules(draft, evidence)
    assert kept.evidence_ids == [1, 2]


def test_an_official_page_without_the_value_does_not_make_an_old_entry_rule_new():
    old = web("other", ["May 2023"]).model_copy(update={"text": "It costs NZD 17."})
    draft = Draft(claims=[claim(1, 2, topic="other", text="An NZeTA costs NZD 17.")],
                  not_found=[], declined=False)  # fmt: skip
    assert apply_rules(draft, {1: web("official", ["8 Nov 2026"]), 2: old})[0] == []


def test_an_entry_rule_shows_its_date_whatever_the_topic():
    (kept,), _ = rules(claim(4, text="Travellers need an ESTA."))
    assert "8 Nov 2026" in kept.text


def test_the_basque_group_eta_is_not_an_entry_rule():
    text = "The Basque separatist group ETA ended its campaign in 2011."
    assert not is_entry(claim(1, topic="other", text=text))
    assert not is_entry(claim(1, topic="other", text="ETA ended its bombing campaign in 2011."))


@pytest.mark.parametrize(
    "text, page, kept",
    [
        ("The museum is closed in January.", "Closed January 12 - March 19, 2027.", False),
        ("The museum is closed during January.", "Closed from 12 January to 19 March.", False),
        ("The museum is closed from 12 January.", "Closed January 12 - March 19, 2027.", True),
        ("The museum is closed in February.", "Closed January 12 - March 19, 2027.", True),
        ("The museum is closed in January.", "Closed in January.", True),
        ("The museum is closed in January.", "Closed January 1 - January 31.", True),
        ("The museum is closed in January.", "Closed 1 to 31 January.", True),
        ("The museum may be closed on some days.", "It may be closed on 3 May.", True),
        ("Open daily in January, closed on January 1.", "Closed January 1.", True),
        ("Open in January, except on 1 January, when it is closed.", "Closed January 1.", True),
        ("Open daily, but closed in January.", "Closed January 12 - March 19.", False),
        ("The museum opens in January.", "Open from January 12.", True),
    ],
)
def test_a_closure_for_part_of_a_month_is_not_given_as_the_whole_month(text, page, kept):
    evidence = {1: EVIDENCE[1].model_copy(update={"text": page})}
    claim = Claim(text=text, evidence_ids=[1], topic="other")
    draft = Draft(claims=[claim], not_found=[], declined=False)
    claims, removed = apply_rules(draft, evidence)
    assert bool(claims) is kept
    assert kept or "part of January" in removed[0].reason


def test_the_writer_is_told_to_keep_the_dates_of_a_closure():
    assert "first and last date" in SYSTEM and "normal hours" in SYSTEM


def test_a_decline_does_not_show_the_notes_of_the_checks():
    draft = Draft(claims=[], not_found=[], declined=True)
    notes = ["A number is not in its evidence: 4.", "Evidence [3] does not state it.", "x"]
    reason = decline_reason(draft, [Removed(claim=claim(1), reason=n) for n in notes])
    assert reason == NOT_CONFIRMED


def test_the_writer_is_told_to_put_a_newer_price_before_an_old_page():
    assert "more than two years old" in SYSTEM


def test_the_writer_is_told_not_to_join_facts():
    assert "Never join two facts" in SYSTEM
