from datetime import date

from conftest import make_guide

from travel_agent.models import Listing, PlaceProfile, Section
from travel_agent.reports.coverage import EXPECTED, assess, coverage_report, sample_values

TODAY = date(2026, 12, 15)


def profile(words=3000, without=(), listing_dates=(), **changes):
    names = [n for n in EXPECTED if n not in without]
    text = "word " * (words // len(names))
    sections = [
        Section(heading=n, path=n, position=i, text=text.strip()) for i, n in enumerate(names)
    ]
    listings = [
        Listing(kind="see", name=f"L{i}", section_path="See", last_edited=d)
        for i, d in enumerate(listing_dates)
    ]
    guide = make_guide(sections=sections, listings=listings, **changes)
    return PlaceProfile(**guide.model_dump())


def test_levels():
    assert assess(profile(words=200), TODAY).level == "limited"
    assert assess(profile(without=["Eat", "Sleep", "Get in"]), TODAY).level == "partial"
    assert assess(profile(without=["Eat"]), TODAY).level == "good"
    assert assess(profile(), TODAY).level == "good"


def test_missing_sections_are_named():
    assert assess(profile(without=["Eat", "Sleep"]), TODAY).missing == ["Eat", "Sleep"]


def test_subsections_count_as_their_section():
    place = profile(without=["Get in"])
    place.sections.append(
        Section(heading="By train", path="Get in > By train", position=99, text="x")
    )
    assert assess(place, TODAY).missing == []


def test_districts_fill_a_citys_gaps():
    city = profile(without=["Eat", "Sleep", "Drink"])
    assert assess(city, TODAY, district_sections={"Eat", "Sleep", "Drink"}).level == "good"


def test_old_and_undated_listings_are_counted_separately():
    c = assess(profile(listing_dates=[date(2020, 8, 19), date(2026, 6, 1), None]), TODAY)
    assert (c.old_listings, c.undated_listings) == (1, 1)


def test_exactly_three_years_is_not_old():
    c = assess(profile(listing_dates=[date(2023, 12, 15), date(2023, 12, 14)]), TODAY)
    assert c.old_listings == 1


def test_sample_is_repeatable_and_only_uses_real_values():
    places = [profile(listing_dates=[date(2020, 1, 1)] * 3, title=f"P{i}") for i in range(5)]
    first = sample_values(places, 10, seed=7)
    assert first == sample_values(places, 10, seed=7)
    assert len(first) == len(set(first)) == 10
    assert all(v.value for v in first)


def test_report_names_what_the_source_has_and_we_do_not_save(store):
    store.replace_guides(
        "Japan",
        [
            make_guide(unsaved_fields={"fax": 3}, unknown_templates=["newbox"]),
            make_guide("Nara", 2, unsaved_fields={"fax": 1, "type": 2}),
        ],
    )
    report = coverage_report(store, {"Japan": []}, TODAY)
    assert "fax (4), type (2)" in report
    assert "newbox (1)" in report
