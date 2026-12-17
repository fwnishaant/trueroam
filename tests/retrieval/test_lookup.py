from datetime import UTC, date, datetime

import pytest
from conftest import make_guide

from travel_agent.models import ClimateMonth, ClimateSource, CountryFact
from travel_agent.retrieval.lookup import climate as climate_evidence
from travel_agent.retrieval.lookup import country_facts, lookup, months_in, places_in

TITLES = {
    "Goa": "Goa", "Mumbai": "Mumbai", "Bombay": "Mumbai", "Chiang Mai": "Chiang Mai",
    "Mai": "Mai", "Along": "Along", "Gujō": "Gujo", "Gujo": "Gujo",
    "Kyoto/North": "Kyoto/North", "Kyoto": "Kyoto", "In": "India",
    "St. Mary's (India)": "St. Mary's (India)",
}  # fmt: skip


@pytest.mark.parametrize(
    "question, expected",
    [
        ("Is Bombay wet in July?", ["Mumbai"]),
        ("Chiang Mai in May", ["Chiang Mai"]),  # the longest name wins
        ("Walking along the goan coast", []),  # ordinary words and part-words
        ("Goa or Gujō?", ["Goa", "Gujo"]),
        ("Is Goa better than Mumbai, or is Goa wetter?", ["Goa", "Mumbai"]),
        ("What is Kyoto's food like?", ["Kyoto"]),
        ("In Goa, what is there to eat?", ["Goa"]),
        ("", []),
    ],
)
def test_places_in(question, expected):
    assert places_in(question, TITLES) == expected


@pytest.mark.parametrize(
    "question, expected",
    [
        ("Kyoto in July and August", [7, 8]),
        ("Kyoto in May", [5]),
        ("May I visit Kyoto?", []),
        ("What may happen in March?", [3]),
        ("Can I march in the parade?", []),
        ("Kyoto from November to February", [11, 12, 1, 2]),
        ("between June and August", [6, 7, 8]),
        ("Is early Dec or late Jan better?", [12, 1]),
        ("Kyoto weather", []),
        ("Nov. to Feb. in Goa", [11, 12, 1, 2]),
        ("from early November to late February", [11, 12, 1, 2]),
        ("mid-June until early August", [6, 7, 8]),
    ],
)
def test_months_in(question, expected):
    assert months_in(question) == expected


NOW = datetime(2026, 12, 15, tzinfo=UTC)


@pytest.fixture
def filled(store):
    nara = make_guide(
        title="Nara", page_id=2, source_url="https://en.wikivoyage.org/Nara", featured=False
    )
    japan = make_guide(title="Japan", page_id=3)
    store.replace_guides("Japan", [make_guide(other_titles=["Kyōto"]), nara, japan])
    store.replace_facts(
        "Japan",
        [
            CountryFact(name="currency", value="yen", source_url="https://w/1", retrieved_at=NOW),
            CountryFact(name="emergency_number", value="119", note="ambulance and fire",
                        source_url="https://w/2", retrieved_at=NOW),
        ],
    )  # fmt: skip
    months = [
        ClimateMonth(month=m, avg_high_c=20 + m, avg_low_c=10, avg_rain_mm=50.5,
                     avg_rainy_days=7.1, years=10)
        for m in range(1, 13)
    ]  # fmt: skip
    source = ClimateSource(
        source_url="https://open-meteo/1",
        first_day=date(2016, 1, 1),
        last_day=date(2025, 12, 31),
        lat=35,
        lon=135.7,
        retrieved_at=NOW,
    )
    store.replace_climate(18579, months, source)
    return store


def climate(evidence):
    return [e for e in evidence if e.kind == "climate"]


def test_climate_is_limited_to_the_months_named(filled):
    (item,) = climate(lookup("Is Kyoto wet in July and August?", filled))
    lines = item.text.split("\n")
    assert len(lines) == 3
    assert "2016 to 2025" in lines[0] and "estimate" in lines[0]
    assert lines[1].startswith("July: average high 27.0 °C, average low 10.0 °C")
    assert "50.5 mm" in lines[1] and "7.1 rainy days" in lines[1]
    assert item.source_url == "https://open-meteo/1"
    assert item.as_of == date(2026, 12, 15)


def test_no_month_gives_all_twelve(filled):
    (item,) = climate(lookup("Kyoto weather", filled))
    assert len(item.text.split("\n")) == 13


def test_place_without_climate_adds_none(filled):
    assert climate(lookup("Nara in July", filled)) == []


def test_facts_come_once_per_country_with_their_own_source(filled):
    facts = [e for e in lookup("Kyoto or Nara?", filled) if e.kind == "fact"]
    assert [f.text for f in facts] == [
        "Japan currency: yen",
        "Japan emergency number: 119 (ambulance and fire)",
    ]
    assert [f.source_url for f in facts] == ["https://w/1", "https://w/2"]


def test_country_and_old_name_are_recognised(filled):
    assert lookup("Kyōto", filled)
    assert [e.kind for e in lookup("What currency does Japan use?", filled)] == ["fact", "fact"]


def test_question_without_a_known_place_finds_nothing(filled):
    assert lookup("What should I pack?", filled) == []


CURRENCY = "Japan currency: yen"
EMERGENCY = "Japan emergency number: 119 (ambulance and fire)"
JULY = (
    "Kyoto, Japan: monthly averages for 2016 to 2025. Rainy days are a weather model's estimate "
    "and can be too high.\nJuly: average high 27.0 °C, average low 10.0 °C, rain 50.5 mm, "
    "7.1 rainy days"
)


@pytest.mark.parametrize(
    "question, expected",
    [
        ("Is Kyoto wet in July?", [JULY, CURRENCY, EMERGENCY]),
        ("Nara in July", [CURRENCY, EMERGENCY]),
        ("is kyoto wet in july?", []),
    ],
)
def test_baseline_lookup_is_unchanged(filled, question, expected):
    assert [e.text for e in lookup(question, filled)] == expected


def test_facts_and_climate_can_be_asked_for_alone(filled):
    assert [e.text for e in country_facts("Japan", filled)] == [CURRENCY, EMERGENCY]
    assert country_facts("Atlantis", filled) == []
    assert climate_evidence(filled.get_place("Kyoto"), [7]).text == JULY
    assert len(climate_evidence(filled.get_place("Kyoto"), []).text.split("\n")) == 13
    assert climate_evidence(filled.get_place("Nara"), [7]) is None
