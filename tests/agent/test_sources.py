from datetime import UTC, date, datetime

import pytest
from conftest import make_guide

from travel_agent.agent.budget import Budget, LimitReached, Limits
from travel_agent.agent.plan import Step
from travel_agent.agent.sources import Sources, dates_in, month_of, named_in, site_kind
from travel_agent.models import ClimateMonth, ClimateSource, CountryFact, Listing
from travel_agent.providers.llm import ProviderError
from travel_agent.providers.search import WebResult
from travel_agent.retrieval.index import Hit
from travel_agent.retrieval.passages import build_passages

NOW = datetime(2026, 12, 17, tzinfo=UTC)
OFFICIAL = {
    "Japan": {"entry": ["mofa.go.jp"], "transport": ["japanrailpass.net"]},
    "India": {"sights": ["tajmahal.gov.in"]},
}


class FakeIndex:
    def __init__(self, passages=()):
        self.passages, self.asked = passages, []

    def search(self, question, *, limit):
        self.asked.append((question, limit))
        return [Hit(passage=p, score=1) for p in self.passages]


class FakeWeb:
    """Replies in order. Each item is a list of addresses, or an error."""

    def __init__(self, *replies):
        self.replies, self.asked = list(replies), []

    def __call__(self, query, domains):
        self.asked.append(list(domains))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return [WebResult(url=u, title=u, content="Text", fetched_at=NOW) for u in reply]


@pytest.fixture
def filled(store):
    def see(name, url, section="See"):
        return Listing(kind="see", name=name, section_path=section, url=url)

    kyoto = make_guide(
        other_titles=["Kyōto"],
        listings=[
            see("Kinkaku-ji", "https://www.shokoku-ji.jp/en/kinkakuji/"),
            see("Cafe Hana", "https://www.facebook.com/hana"),
            see("Hana Garden", "http://hana.blogspot.in/"),
            see("Temple", "http://wrong.example"),
            see("Nishiki Temple", "nishiki.example/visit"),
        ],
    )
    district = make_guide(
        title="Kyoto/North", page_id=2, listings=[see("Ryoan-ji", "http://www.ryoanji.jp/")]
    )
    nara = make_guide(title="Nara", page_id=3)
    store.replace_guides("Japan", [kyoto, district, nara])
    store.replace_facts(
        "Japan",
        [CountryFact(name="currency", value="yen", source_url="https://w/1", retrieved_at=NOW)],
    )
    months = [
        ClimateMonth(month=m, avg_high_c=m, avg_low_c=0, avg_rain_mm=5, avg_rainy_days=1, years=10)
        for m in range(1, 13)
    ]
    source = ClimateSource(
        source_url="https://open-meteo/1", first_day=date(2016, 1, 1),
        last_day=date(2025, 12, 31), lat=35, lon=135.7, retrieved_at=NOW,
    )  # fmt: skip
    store.replace_climate(18579, months, source)
    return store


def sources(store, web=None, index=None, limits=None):
    return Sources(
        index or FakeIndex(), store, web or FakeWeb(), OFFICIAL, Budget(limits or Limits())
    )


def step(source, question="x", places=("Kyoto",), **more):
    return Step(question=question, source=source, places=list(places), **more)


@pytest.mark.parametrize(
    "url, kind",
    [
        ("https://www.tajmahal.gov.in/ticketing.aspx", "official"),
        ("https://TajMahal.gov.in:443/x", "official"),
        ("https://himejicastle.jp/en/", "listed"),
        ("https://tajmahal.gov.in.example.com/", "other"),
        ("https://fakehimejicastle.jp/", "other"),
        ("https://faketajmahal.gov.in/", "other"),
        ("https://tajmahal.gov.in@example.com/", "other"),
        ("https://example.com/tajmahal.gov.in", "other"),
        ("not an address", "other"),
        ("http://[broken", "other"),
    ],
)
def test_look_alike_sites_are_not_official(url, kind):
    assert site_kind(url, {"tajmahal.gov.in"}, {"himejicastle.jp"}) == kind


def test_official_sites_are_searched_first(filled):
    web = FakeWeb(["https://www.mofa.go.jp/visa"])
    found, notes = sources(filled, web).run(step("web", topic="entry"))
    assert [(e.site, e.fetched) for e in found] == [("official", date(2026, 12, 17))]
    assert web.asked == [["mofa.go.jp"]]


def test_an_open_search_follows_only_when_official_sites_have_nothing(filled):
    web = FakeWeb([], ["https://blog.example/visa"])
    found, notes = sources(filled, web).run(step("web", topic="entry"))
    assert [e.site for e in found] == ["other"]
    assert web.asked == [["mofa.go.jp"], []]
    assert any("official" in n for n in notes)


def test_a_retry_goes_straight_to_the_open_web(filled):
    web = FakeWeb(["https://www.mofa.go.jp/visa"])
    found, _ = sources(filled, web).run(step("web", topic="entry"), retry=True)
    assert web.asked == [[]] and found[0].site == "official"


def test_a_sights_own_website_is_listed_not_official(filled):
    web = FakeWeb(["https://www.shokoku-ji.jp/en/", "https://www.ryoanji.jp/"])
    question = "What does Kinkaku-ji in Kyoto cost, and RYŌAN-JI?"
    found, _ = sources(filled, web).run(step("web", question, topic="price"))
    assert [e.site for e in found] == ["listed", "listed"]
    assert set(web.asked[0]) == {"japanrailpass.net", "shokoku-ji.jp", "ryoanji.jp"}


@pytest.mark.parametrize(
    "name, question, same",
    [
        ("Torre dos Clérigos", "Until when is the Clérigos Tower in Porto open?", True),
        ("Museu Picasso", "What does the Picasso Museum cost?", True),
        ("Castelo de São Jorge", "When does São Jorge Castle close?", True),
        ("Torre dos Clérigos", "Until when is the tower in Porto open?", False),
        ("Museu Picasso", "What does the Miró Museum cost?", False),
        ("Torre", "Until when is the Clérigos Tower open?", False),
        ("Café Clérigos", "Until when is the Clérigos Tower open?", False),
    ],
)
def test_a_sight_is_known_by_its_english_name(name, question, same):
    assert named_in(name, question) is same


def test_shared_hosts_are_never_listed(filled):
    web = FakeWeb(["https://www.facebook.com/hana"])
    question = "When are Cafe Hana and Hana Garden in Kyoto open?"
    found, _ = sources(filled, web).run(step("web", question, topic="hours"))
    assert web.asked == [["japanrailpass.net"]]
    assert found[0].site == "other"


def test_a_general_name_inside_a_longer_name_is_ignored(filled):
    web = FakeWeb(["https://nishiki.example/visit"])
    sources(filled, web).run(step("web", "Nishiki Temple in Kyoto price", topic="price"))
    assert set(web.asked[0]) == {"japanrailpass.net", "nishiki.example"}


def test_a_place_without_climate_gives_a_note_and_no_evidence(filled):
    found, notes = sources(filled).run(step("climate", places=["Nara"]))
    assert found == [] and "Nara" in notes[0]


def test_climate_uses_the_months_and_every_place(filled):
    found, notes = sources(filled).run(step("climate", places=["kyoto", "Nara"], months=[7]))
    assert len(found) == 1 and "July" in found[0].text and "August" not in found[0].text
    assert "Nara" in notes[0]


def test_the_weather_of_a_country_is_that_of_its_places_with_stored_weather(filled):
    japan = [make_guide(title="Japan", page_id=5, kind="country"), make_guide(),
             make_guide(title="Nara", page_id=3)]  # fmt: skip
    filled.replace_guides("Japan", japan)
    found, notes = sources(filled).run(step("climate", places=["Japan"], months=[12]))
    assert [e.title for e in found] == ["Kyoto: climate"]
    assert notes == ["Weather is stored for places, not for all of Japan: Kyoto."]
    # A town of another country does not hide it, and a town of its own is enough.
    filled.replace_guides("India", [make_guide(title="Leh", page_id=9, country="India")])
    found, _ = sources(filled).run(step("climate", places=["Japan", "Leh"]))
    assert [e.title for e in found] == ["Kyoto: climate"]
    found, notes = sources(filled).run(step("climate", places=["Japan", "Nara"]))
    assert found == [] and notes == ["No climate is stored for Nara."]


def test_an_unknown_place_is_named_and_never_replaced(filled):
    found, notes = sources(filled).run(step("climate", places=["Kyotto"]))
    assert found == [] and "Kyotto" in notes[0]


def test_facts_come_from_the_country_of_the_place(filled):
    found, _ = sources(filled).run(step("facts"))
    assert [e.text for e in found] == ["Japan currency: yen"]


def test_guide_search_is_limited_and_repeats_are_kept_once(filled):
    index = FakeIndex(build_passages(filled.get_place("Kyoto")))
    used = sources(filled, index=index)
    first, _ = used.run(step("guide", "Kinkaku-ji"))
    again, _ = used.run(step("guide", "Kinkaku-ji price"))
    assert first and again == []
    assert index.asked == [("Kinkaku-ji", 6), ("Kinkaku-ji price", 6)]


def test_web_failure_gives_a_note_and_keeps_other_evidence(filled):
    used = sources(filled, FakeWeb(ProviderError("tavily search failed (Timeout).")))
    kept, _ = used.run(step("facts"))
    found, notes = used.run(step("web"))
    assert kept and found == []
    assert "tavily search failed" in notes[-1]
    assert isinstance(used.web_error, ProviderError)


def test_the_web_limit_is_raised_before_searching(filled):
    web = FakeWeb([])
    with pytest.raises(LimitReached):
        sources(filled, web, limits=Limits(web_searches=0)).run(step("web"))
    assert web.asked == []


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Updated 8 Nov 2023. Fees apply.", ["8 Nov 2023"]),
        ("Last updated: November 8, 2023", ["November 8, 2023"]),
        ("Published 2023-11-08 and 08/11/2023", ["2023-11-08", "08/11/2023"]),
        ("更新日 2026年11月25日", ["2026年11月25日"]),
        ("From 1st March 2026, again from 1st March 2026", ["1st March 2026"]),
        ("Last updated March 2019", ["March 2019"]),
        ("Updated: 8th of November 2023", ["8th of November 2023"]),
        ("2019年4月 and 令和5年4月1日", ["2019年4月", "令和5年4月1日"]),
        ("ปรับปรุง 8 พ.ย. 2566", ["8 พ.ย. 2566"]),
        ("ปรับปรุง 8 พฤศจิกายน 2566", ["8 พฤศจิกายน 2566"]),
        ("Open daily 9:00-17:00, fee 2500 yen", []),
        ("ราคา 8 บาท 2500 คน", []),
        ("", []),
    ],
)
def test_dates_on_the_page_are_kept(text, expected):
    assert dates_in(text) == expected


def test_the_same_page_under_two_addresses_is_kept_once(filled):
    web = FakeWeb(["https://www.mofa.go.jp/visa", "https://mofa.go.jp/visa?page=2"])
    found, _ = sources(filled, web).run(step("web", topic="entry"))
    assert [e.source_url for e in found] == ["https://www.mofa.go.jp/visa"]


def test_passages_with_a_low_score_are_left_out(filled):
    index = FakeIndex(build_passages(filled.get_place("Kyoto"))[:2])
    index.search = lambda question, limit: [
        Hit(passage=p, score=s) for p, s in zip(index.passages, (0.9, 0.05), strict=True)
    ]
    found, notes = sources(filled, index=index).run(step("guide"))
    assert len(found) == 1 and "1 " in notes[0]


def test_a_name_shared_by_two_countries_is_not_guessed(filled):
    shikoku = make_guide(title="Kochi (Shikoku)", page_id=8)
    filled.replace_guides("Japan", [shikoku])
    filled.replace_guides("India", [make_guide(title="Kochi", page_id=9, country="India")])
    for name in ("Kōchi", "kochi"):
        found, notes = sources(filled).run(step("climate", places=[name]))
        assert found == [] and "more than one country" in notes[0]
    _, notes = sources(filled).run(step("climate", places=["Kochi"]))
    assert "more than one country" in notes[0]  # spelled as the title, so it is used, with a note
    assert "No climate is stored for Kochi." in notes[1]


def test_the_guides_are_also_searched_with_the_users_question(filled):
    index = FakeIndex(build_passages(filled.get_place("Kyoto")))
    used = Sources(index, filled, FakeWeb(), OFFICIAL, Budget(Limits()), question="How high?")
    used.run(step("guide", "Keylong height in feet"))
    used.run(step("guide", "Leh height"))
    assert index.asked == [("Keylong height in feet", 6), ("How high?", 6), ("Leh height", 6)]


def test_a_guide_passage_keeps_the_dates_in_its_text(filled):
    passage = build_passages(filled.get_place("Kyoto"))[0]
    passage = passage.model_copy(update={"text": f"As of May 2025, it costs ¥500. {passage.text}"})
    used = Sources(FakeIndex([passage]), filled, FakeWeb(), OFFICIAL, Budget(Limits()))
    found, _ = used.run(step("guide", "Kinkaku-ji price"))
    assert found[0].dates_in_text[0] == "May 2025"


def test_the_too_far_note_counts_only_the_steps_own_passages(filled):
    passages = build_passages(filled.get_place("Kyoto"))[:2]

    class Index(FakeIndex):
        def search(self, question, *, limit):
            score = 0 if question == "How high?" else 1
            return [Hit(passage=p, score=score) for p in self.passages]

    used = Sources(
        Index(passages), filled, FakeWeb(), OFFICIAL, Budget(Limits()), question="How high?"
    )
    _, notes = used.run(step("guide", "Leh height"))
    assert not [note for note in notes if "too far" in note]


def test_no_country_named_means_no_official_list(filled):
    web = FakeWeb(["https://mofa.go.jp/visa"])
    found, _ = sources(filled, web).run(step("web", places=[], topic="entry"))
    assert web.asked == [[]]  # one search of the open web, not the sites of every country
    assert found[0].site == "official"  # but a known official site is still recognised


def test_a_short_name_is_used_when_its_country_is_named(filled):
    filled.replace_guides("New Zealand", [
        make_guide(title="Queenstown (New Zealand)", page_id=20, country="New Zealand"),
        make_guide(title="New Zealand", page_id=21, country="New Zealand", kind="country"),
    ])  # fmt: skip
    filled.replace_guides("South Africa", [
        make_guide(title="Queenstown (South Africa)", page_id=22, country="South Africa")
    ])  # fmt: skip
    _, notes = sources(filled).run(step("climate", places=["Queenstown", "New Zealand"]))
    assert notes == ["No climate is stored for Queenstown (New Zealand)."]
    _, notes = sources(filled).run(step("climate", places=["Queenstown"]))
    assert len(notes) == 1 and "more than one country" in notes[0]


@pytest.mark.parametrize(
    "written, month",
    [
        ("12/08/2026", (2026, 8)),  # August or December: the older one
        ("08/12/2026", (2026, 8)),
        ("25/11/2026", (2026, 11)),
        ("11/25/2026", (2026, 11)),
        ("2026-12-08", (2026, 12)),  # year first is never unclear
        ("2026년 12월 1일", (2026, 12)),
        ("2026年11月25日", (2026, 11)),
    ],
)
def test_an_unclear_date_takes_the_older_reading(written, month):
    assert month_of(written) == month


def test_korean_dates_are_read():
    text = "최종 수정 2026년 12월 1일, 2025년 3월"
    assert dates_in(text) == ["2026년 12월 1일", "2025년 3월"]
