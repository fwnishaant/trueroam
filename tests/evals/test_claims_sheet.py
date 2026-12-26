from datetime import date
from types import SimpleNamespace

from test_baseline_eval import reply

from travel_agent.agent.write import Claim
from travel_agent.evals.claims_sheet import (
    answer_claims,
    claims_sheet,
    excerpt,
    from_answers,
    from_guides,
)


def evidence(text="Entry: ¥500."):
    return reply().evidence[0].model_copy(update={"text": text})


def guide(place, country, *claims):
    return SimpleNamespace(
        place=place,
        country=country,
        sections=[
            SimpleNamespace(claims=[Claim(text=c, evidence_ids=[7], topic="other") for c in claims])
        ],
        evidence={7: evidence(f"Page of {place}")},
    )


def test_an_answer_is_split_at_its_source_marks():
    text = (
        "Entry is 2,500 yen. ([1], [2] page read on 2026-12-25; and 1 more source) [1] [2] "
        "It opens at 9 a.m. on St. James day. [3] Not found: parking."
    )
    assert answer_claims(text) == [
        ("Entry is 2,500 yen. ([1], [2] page read on 2026-12-25; and 1 more source)", [1, 2]),
        ("It opens at 9 a.m. on St. James day.", [3]),
    ]


def test_one_claim_from_one_guide_of_each_country_the_same_every_time():
    guides = [guide("Rome", "Italy", "A.", "B."), guide("Bari", "Italy", "C."),
              guide("Nice", "France", "D."), guide("Oslo", "Norway")]  # fmt: skip
    found = from_guides(guides, seed=1)
    assert [c.about.split(", ")[1] for c in found] == ["France", "Italy"]
    assert found[0].claim == "D." and found[0].evidence[0].text == "Page of Nice"
    assert found == from_guides(list(reversed(guides)), seed=1)


def test_one_claim_from_each_answer_and_none_from_a_decline():
    rows = [
        SimpleNamespace(id="f1", answer=reply("It costs ¥500. [1]")),
        SimpleNamespace(id="f2", answer=reply("No data.", citations=(), declined=True)),
        SimpleNamespace(id="f3", answer=None),
    ]
    found = from_answers(rows, count=30, seed=1)
    assert [(c.id, c.claim) for c in found] == [("f1", "It costs ¥500.")]
    assert found[0].evidence == [rows[0].answer.evidence[0]]


def test_a_long_page_is_cut_to_the_part_about_the_claim():
    page = "Nothing here. " * 200 + "The castle costs 750 yen. " + "Other words. " * 200
    part = excerpt("Castle entry is 750 yen.", page)
    assert "750 yen" in part and len(part) < 1600
    assert excerpt("Any.", "Short page.") == "Short page."
    year = "February: average low -15.5 °C. " + "Another month: average low 1.0 °C. " * 30
    assert excerpt("The coolest month is February.", year) == year.strip()  # a year of weather


def test_the_sheet_shows_the_source_text_and_leaves_the_mark_empty():
    rows = [SimpleNamespace(id="f1", answer=reply("It costs ¥500. [1]"))]
    claims = from_guides([guide("Nice", "France", "D.")], 1) + from_answers(rows, 30, 1)
    text = claims_sheet(claims, date(2026, 12, 26))
    assert "2 claims" in text and "Page of Nice" in text and "It costs ¥500." in text
    assert text.count("**Your mark (yes or no):** \n") == 2
