from datetime import UTC, date, datetime

import pytest
from conftest import make_guide

from travel_agent.guides.material import gather
from travel_agent.models import ClimateMonth, ClimateSource, CountryFact, Section

NOW = datetime(2026, 12, 1, tzinfo=UTC)
NAMES = ["Overview", "Understand", "See", "Do", "Eat", "Drink", "Sleep", "Get in", "Get around",
         "Buy", "Connect", "Respect", "Stay safe", "Stay healthy", "Go next"]  # fmt: skip


def sections(*names, text="Some text about it."):
    return [
        Section(heading=n, path=n, position=i, text=f"{n}: {text}") for i, n in enumerate(names)
    ]


def put(store, guide, facts=(), months=0):
    store.replace_guides("Japan", [guide, make_guide(title="Japan", page_id=3, kind="country")])
    made = [
        CountryFact(name=n, value=v, source_url="https://w", retrieved_at=NOW) for n, v in facts
    ]
    store.replace_facts("Japan", made)
    if months:
        source = ClimateSource(
            source_url="https://om",
            first_day=date(2016, 1, 1),
            last_day=date(2025, 12, 31),
            lat=35,
            lon=135.7,
            retrieved_at=NOW,
        )
        store.replace_climate(guide.page_id, [
            ClimateMonth(month=m, avg_high_c=20, avg_low_c=10, avg_rain_mm=50, avg_rainy_days=7,
                         years=10) for m in range(1, months + 1)], source)  # fmt: skip
    return store


def titles(material, part):
    return [e.title for e in material.parts[part]]


def test_each_part_takes_its_guide_sections(store):
    m = gather("Kyoto", put(store, make_guide(sections=sections(*NAMES), listings=[])))
    assert titles(m, "overview") == ["Kyoto > Overview", "Kyoto > Understand"]
    assert titles(m, "sights") == ["Kyoto > See", "Kyoto > Do"]
    assert titles(m, "food") == ["Kyoto > Eat", "Kyoto > Drink"]
    assert titles(m, "stay") == ["Kyoto > Sleep"]
    assert titles(m, "arrival") == ["Kyoto > Get in"]
    assert titles(m, "getting_around") == ["Kyoto > Get around"]
    assert titles(m, "money") == ["Kyoto > Buy"] and titles(m, "connect") == ["Kyoto > Connect"]
    assert titles(m, "customs") == ["Kyoto > Respect"] and titles(m, "safety") == [
        "Kyoto > Stay safe"
    ]
    assert titles(m, "health") == ["Kyoto > Stay healthy"]
    assert m.kind == "place" and m.country == "Japan"


def test_best_months_come_from_climate(store):
    m = gather("Kyoto", put(store, make_guide(), months=12))
    (item,) = m.parts["best_months"]
    assert item.kind == "climate" and "December" in item.text
    assert gather("Japan", store).parts["best_months"] == []


def test_facts_fill_money_connect_and_emergency(store):
    facts = [("currency", "yen"), ("plug_type", "Type A"), ("voltage", "100 V"),
             ("emergency_number", "119"), ("capital", "Tokyo")]  # fmt: skip
    m = gather("Kyoto", put(store, make_guide(sections=[], listings=[]), facts))
    assert titles(m, "money") == ["Japan: currency"]
    assert titles(m, "connect") == ["Japan: plug type", "Japan: voltage"]
    assert titles(m, "emergency") == ["Japan: emergency number"]


def test_entry_and_checklist_hold_no_stored_text(store):
    m = gather("Kyoto", put(store, make_guide(sections=sections(*NAMES))))
    assert m.parts["entry"] == [] and m.parts["checklist"] == []


def test_a_part_is_capped_at_2500_letters(store):
    lines = "\n".join(
        f"Temple number {n} is worth a long visit in the morning." for n in range(160)
    )
    big = [Section(heading="See", path="See", position=0, text=lines)]
    m = gather("Kyoto", put(store, make_guide(sections=big, listings=[])))
    texts = [e.text for e in m.parts["sights"]]
    assert 0 < sum(map(len, texts)) <= 2500 and all(t in lines for t in texts)


def test_a_place_with_little_text_is_limited(store):
    assert gather("Kyoto", put(store, make_guide())).limited
    rich = sections(*NAMES, text="Long text. " * 30)
    assert not gather("Kyoto", put(store, make_guide(sections=rich))).limited


def test_an_unknown_title_gives_none(store):
    assert gather("Atlantis", store) is None


def test_customs_safety_and_health_come_from_the_country_when_the_place_has_none(store):
    country = sections("Respect", "Stay safe", "Overview")
    japan = make_guide(title="Japan", page_id=3, kind="country", sections=country, listings=[])
    store.replace_guides("Japan", [make_guide(sections=sections("See"), listings=[]), japan])
    m = gather("Kyoto", store)
    assert titles(m, "customs") == ["Japan > Respect"]
    assert titles(m, "safety") == ["Japan > Stay safe"]
    assert titles(m, "overview") == [] and titles(m, "health") == []


def test_the_warmest_coolest_driest_and_wettest_months_are_worked_out_in_code(store):
    put(store, make_guide())
    source = ClimateSource(source_url="https://om", first_day=date(2016, 1, 1),
                           last_day=date(2025, 12, 31), lat=35, lon=135.7,
                           retrieved_at=NOW)  # fmt: skip
    months = [ClimateMonth(month=m, avg_high_c=10 + m, avg_low_c=m - 5,
                           avg_rain_mm=100 - m, avg_rainy_days=5, years=10)
              for m in range(1, 13)]  # fmt: skip
    months[6] = months[6].model_copy(update={"avg_rain_mm": 300})  # July
    months[7] = months[7].model_copy(update={"avg_high_c": 40})  # August
    store.replace_climate(18579, months, source)
    (item,) = gather("Kyoto", store).parts["best_months"]
    assert "Warmest month (highest average high): August, 40.0 °C." in item.text
    assert "Coolest month (lowest average low): January, -4.0 °C." in item.text
    assert "Driest month (least rain): December, 88.0 mm." in item.text
    assert "Wettest month (most rain): July, 300.0 mm." in item.text


def test_visa_rules_do_not_push_the_trains_out_of_getting_around(store):
    made = [
        Section(heading="Get around", path="Get around", position=0, text="Get a visa. " * 100),
        Section(heading="Get around", path="Get around", position=1, text="More visas. " * 100),
        Section(heading="By train", path="Get around > By train", position=2, text="Go. " * 100),
    ]
    m = gather("Kyoto", put(store, make_guide(sections=made, listings=[])))
    assert "Kyoto > Get around > By train" in titles(m, "getting_around")


def test_border_sections_without_visa_words_do_not_push_out_the_flights(store):
    airports, goods, flights = "Delhi and Mumbai. " * 60, "Gifts. " * 180, "Fly in. " * 100
    made = [
        Section(heading="e-Visa", path="Get in > Visa rules > e-Visa", position=0, text=airports),
        Section(heading="Customs", path="Get in > Customs", position=1, text=goods),
        Section(heading="By plane", path="Get in > By plane", position=2, text=flights),
    ]
    m = gather("Kyoto", put(store, make_guide(sections=made, listings=[])))
    assert titles(m, "arrival")[0] == "Kyoto > Get in > By plane"


def test_visa_entry_and_customs_sections_never_reach_the_writer(store):
    made = [
        Section(heading="Get in", path="Get in", position=0,
                text="Entry restriction: Only through one airport."),
        Section(heading="Entry requirements", path="Get in > Entry requirements", position=1,
                text="You need to fill out a TDAC card."),
        Section(heading="Customs", path="Get in > Customs", position=2, text="Gifts up to 4,000."),
        Section(heading="By plane", path="Get in > By plane", position=3, text="Fly to Osaka."),
    ]  # fmt: skip
    m = gather("Kyoto", put(store, make_guide(sections=made, listings=[])))
    assert titles(m, "arrival") == ["Kyoto > Get in > By plane"]


@pytest.mark.parametrize(("heading", "part"), [
    ("See and do", "sights"), ("See & do", "sights"), ("Eat and drink", "food"),
    ("Eat & drink", "food"), ("Get in and around", "arrival"), ("Fees and permits", "money"),
])  # fmt: skip
def test_joined_headings_are_not_lost(store, heading, part):
    section = Section(heading=heading, path=heading, position=0, text="Something useful.")
    store.replace_guides("Japan", [make_guide(sections=[section], listings=[])])
    assert [e.text for e in gather("Kyoto", store).parts[part]] == ["Something useful."]
