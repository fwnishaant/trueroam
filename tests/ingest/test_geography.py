from datetime import UTC, datetime

import pytest

from travel_agent.config import PROJECT_ROOT
from travel_agent.ingest.dump import RawPage
from travel_agent.ingest.geography import assign_countries, read_parent, resolve_title
from travel_agent.ingest.pipeline import (
    ConfigError,
    basic_countries,
    build_basic,
    build_guides,
    load_parent_overrides,
)


def page(title, text="", page_id=None, redirect_to=None):
    return RawPage(
        page_id=page_id or abs(hash(title)) % 10**9,
        title=title,
        revision_id=99,
        revised_at=datetime(2026, 11, 1, tzinfo=UTC),
        redirect_to=redirect_to,
        wikitext=text,
    )


def test_follows_parents_and_redirects_to_country():
    a = assign_countries(
        {
            "Kyoto/Higashiyama": "Kyoto",
            "Kyoto": "Kansai region",
            "Kansai": "Japan",
            "Japan": "East Asia",
        },
        {"Kansai region": "Kansai"},
        {"Japan"},
    )
    assert a.country_of == {t: "Japan" for t in ("Kyoto/Higashiyama", "Kyoto", "Kansai", "Japan")}


def test_bad_parent_links_are_reported_not_guessed():
    a = assign_countries({"A": "B", "B": "A", "C": "Nowhere", "D": None}, {}, {"Japan"})
    assert a.country_of == {}
    assert a.problems == {"A": "loop", "B": "loop", "C": "missing_parent", "D": "no_country"}


def test_resolving_titles():
    redirects = {"Bombay": "Mumbai city", "Mumbai city": "Mumbai", "X": "Y", "Y": "X"}
    assert resolve_title("Bombay", redirects) == "Mumbai"
    assert resolve_title("kansai_region", {"Kansai region": "Kansai#See"}) == "Kansai"
    assert resolve_title("X", redirects) in {"X", "Y"}  # a redirect loop must end


def test_invisible_characters_in_titles_are_ignored():
    assert read_parent("{{IsPartOf|Malda (district)\u200e}}") == "Malda (district)"
    assert resolve_title("Kyoto\u200f", {}) == "Kyoto"


def test_parent_inside_a_comment_is_ignored():
    assert read_parent("<!-- {{IsPartOf|Wrong}} -->{{isPartOf | Right_Place }}") == "Right Place"
    assert read_parent("no parent") is None


WORLD = [
    page("Thailand", "{{IsPartOf|Asia}}{{usablecountry}}", 1),
    page("Southern Thailand", "{{IsPartOf|Thailand}}{{usableregion}}", 2),
    page("Krabi", "'''Krabi''' may mean [[Krabi Town]]{{disamb}}", 3),
    page("Krabi Town", "{{IsPartOf|Southern Thailand}}{{usablecity}}", 4),
    page("Muang Krabi", redirect_to="Krabi Town", page_id=5),
    page("Paris", "{{IsPartOf|France}}{{starcity}}", 6),
    page("Lost Town", "{{IsPartOf|Deleted Province}}{{usablecity}}", 7),
]


def test_featured_disambiguation_page_stops_with_clear_message():
    with pytest.raises(ConfigError, match="Krabi.*not a destination guide"):
        build_guides({"Thailand": ["Krabi"]}, WORLD, {})


def test_featured_place_in_another_country_is_refused():
    with pytest.raises(ConfigError, match="Paris"):
        build_guides({"Thailand": ["Paris"]}, WORLD, {})


def test_builds_guides_with_sources():
    result = build_guides({"Thailand": ["Muang Krabi"]}, WORLD, {4: "Q42"})
    guides = {g.title: g for g in result.guides["Thailand"]}
    assert set(guides) == {"Thailand", "Southern Thailand", "Krabi Town"}
    krabi = guides["Krabi Town"]
    assert (krabi.featured, krabi.country, krabi.wikidata_id) == (True, "Thailand", "Q42")
    assert krabi.source_url == "https://en.wikivoyage.org/w/index.php?title=Krabi_Town&oldid=99"
    assert not guides["Southern Thailand"].featured
    assert result.problems["Lost Town"] == "missing_parent"


def test_parent_chain_ending_at_a_disambiguation_page_is_reported():
    world = [*WORLD, page("Ao Nang", "{{IsPartOf|Krabi}}{{usablecity}}", 8)]
    result = build_guides({"Thailand": []}, world, {})
    assert result.problems["Ao Nang"] == "ambiguous_parent"
    assert result.problems["Krabi"] == "no_country"  # the page itself is not a lost guide


def test_checked_parent_correction_is_used():
    world = [*WORLD, page("Ao Nang", "{{IsPartOf|Krabi}}{{usablecity}}", 8)]
    result = build_guides({"Thailand": []}, world, {}, {"Ao Nang": "Southern Thailand"})
    guide = next(g for g in result.guides["Thailand"] if g.title == "Ao Nang")
    assert guide.parent == "Southern Thailand"


def test_redirects_become_other_titles_of_the_guide():
    world = [*WORLD, page("Old Krabi", redirect_to="Muang Krabi#See", page_id=9)]
    guides = build_guides({"Thailand": []}, world, {}).guides["Thailand"]
    titles = {g.title: g.other_titles for g in guides}
    assert titles["Krabi Town"] == ["Muang Krabi", "Old Krabi"]
    assert titles["Thailand"] == []


def test_hawaii_belongs_to_the_united_states():
    overrides = load_parent_overrides(PROJECT_ROOT / "config" / "parent_overrides.yaml")
    parents = {"Honolulu": "Oahu", "Oahu": "Hawaii", "Hawaii": "Polynesia", "Polynesia": "Oceania"}
    parents["United States"] = "North America"
    pages = [page(t, f"{{{{IsPartOf|{p}}}}}{{{{usablecity}}}}") for t, p in parents.items()]
    built = build_guides({"United States": ["Honolulu"]}, pages, {}, overrides)
    assert "Honolulu" in {g.title for g in built.guides["United States"]}


def test_basic_takes_the_country_page_only():
    world = [
        page("Peru", "{{IsPartOf|South America}}{{usablecountry}}", 11),
        page("Cusco", "{{IsPartOf|Peru}}{{guidecity}}", 12),
        page("Republic of Peru", redirect_to="Peru", page_id=13),
        page("Japan", "{{IsPartOf|East Asia}}{{guidecountry}}", 14),
        page("Ryukyu Kingdom", "{{IsPartOf|Japan}}{{outlinecountry}}", 15),  # stored with Japan
    ]
    assert basic_countries(world, {"Japan"}) == ["Peru"]
    [peru] = build_basic(world, {11: "Q419"}, {"Japan"})
    assert (peru.title, peru.country, peru.wikidata_id) == ("Peru", "Peru", "Q419")
    assert not peru.featured and peru.other_titles == ["Republic of Peru"]
