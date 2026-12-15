from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from travel_agent.ingest.dump import RawPage
from travel_agent.ingest.wikitext import parse_guide

FIXTURES = Path(__file__).parents[1] / "fixtures"


def guide(text, title="Test"):
    return parse_guide(
        RawPage(
            page_id=1,
            title=title,
            revision_id=10,
            revised_at=datetime(2026, 11, 20, tzinfo=UTC),
            wikitext=text,
        )
    )


@pytest.fixture(scope="module")
def higashiyama():
    text = (FIXTURES / "kyoto_higashiyama.wiki").read_text(encoding="utf-8")
    return guide(text, "Kyoto/Higashiyama")


def test_reads_place_details():
    g = guide("{{Geo|35.01|135.78|zoom=14}}\n{{ispartof|Kyoto}}\n{{usabledistrict}}")
    assert (g.lat, g.lon, g.parent) == (35.01, 135.78, "Kyoto")
    assert (g.kind, g.quality) == ("district", "usable")


def test_parent_underscores_become_spaces():
    assert guide("{{IsPartOf|Northern_Hokkaido}}").parent == "Northern Hokkaido"


def test_keeps_listing_details_and_age(higashiyama):
    temple = next(x for x in higashiyama.listings if x.name == "Kiyomizu Temple")
    assert temple.kind == "see"
    assert temple.price == "¥400 adults, ¥200 children 6–15 years"
    assert temple.hours == "Daily: 06:00–18:00 (varies, check website)"
    assert temple.last_edited == date(2020, 8, 19)
    assert (temple.lat, temple.lon) == (34.994831, 135.785003)
    assert temple.wikidata_id == "Q221716"


def test_real_guide_has_no_leftover_markup(higashiyama):
    assert (higashiyama.kind, higashiyama.parent) == ("district", "Kyoto")
    text = "\n".join(s.text for s in higashiyama.sections)
    assert "Kiyomizu Temple: This temple complex" in text
    for junk in ("{{", "}}", "[[", "]]", "'''", "<ref", "&ndash;", "thumb|"):
        assert junk not in text, junk


@pytest.mark.parametrize("value", ["", "soon", "2020-13-45"])
def test_bad_edit_date_is_unknown_but_listing_is_kept(value):
    g = guide("==See==\n{{see|name=A|price=about 5|lastedit=" + value + "}}")
    assert g.listings[0].last_edited is None
    assert g.listings[0].price == "about 5"


def test_text_is_clean_and_keeps_link_words():
    g = guide("==Get in==\n===By train===\nTake the '''[[Shinkansen|bullet train]]'''.<ref>x</ref>")
    assert g.sections[0].path == "Get in > By train"
    assert g.sections[0].heading == "By train"
    assert g.sections[0].text == "Take the bullet train."


def test_lead_text_is_the_overview():
    g = guide("{{pagebanner|x.jpg}}\n'''Kyoto''' is old.\n\n==See==\nTemples.")
    assert [(s.path, s.text) for s in g.sections] == [
        ("Overview", "Kyoto is old."),
        ("See", "Temples."),
    ]


def test_images_tables_and_comments_are_removed():
    g = guide(
        "==See==\n[[File:A.jpg|thumb|A caption with [[link]]]]Before\n"
        "{| class=wikitable\n|cell\n|}\n<!-- hidden -->After"
    )
    assert "caption" not in g.sections[0].text
    assert "cell" not in g.sections[0].text
    assert "hidden" not in g.sections[0].text
    assert "Before" in g.sections[0].text and "After" in g.sections[0].text


def test_missing_listing_values_stay_missing():
    x = guide("==Eat==\n{{eat|name=Cafe|price=|hours= |lat=|long=}}").listings[0]
    assert (x.price, x.hours, x.lat, x.lon, x.section_path) == (None, None, None, None, "Eat")


def test_impossible_coordinates_are_dropped():
    g = guide("{{geo|135.7|35.0}}")
    assert (g.lat, g.lon) == (None, None)


def test_disambiguation_is_flagged():
    assert guide("'''Krabi''' may mean:\n{{disamb}}").is_disambiguation
    assert not guide("{{usablecity}}").is_disambiguation


@pytest.mark.parametrize(
    ("wiki", "expected"),
    [
        ("It is {{km|5}} away", "It is 5 km away"),
        ("a {{convert|3|km|mi|adj=on}} walk", "a 3 km walk"),
        ("{{cvt|857|by|540|ft}}", "857 by 540 ft"),
        ("{{convert|3|to|5|km}}", "3 to 5 km"),
        ("about {{C|35}} in May", "about 35 °C in May"),
        ("costs {{JPY|700}}", "costs 700 JPY"),
        ("{{currency|JPY|2800}}", "2800 JPY"),
        (
            "from {{Marker|type=go|name=Abashiri station|lat=44.0|long=144.2}}",
            "from Abashiri station",
        ),
        ("{{station|Agartala|city=india|nfr}}", "Agartala"),
        ("{{lang|ja|網走}}", "網走"),
        ("{{lang-th|บุหงา}}", "บุหงา"),
        ("{{phone|+91 3192 232694}}", "+91 3192 232694"),
        ("open {{time|08:30|16:30}}", "open 08:30–16:30"),
        ("{{warningbox|It is '''illegal''' to visit.}}", "Warning: It is illegal to visit."),
        ("{{obsolete|closed since 2024}}", "Possibly outdated: closed since 2024"),
        ("{{infobox|Gates|There were 52 gates.}}", "Gates: There were 52 gates."),
        ("x{{dead link|date=November 2026}}", "x"),
        ("[[Kyoto#Eat|food]] and [https://a.test a site]", "food and a site"),
        ("6&ndash;8&nbsp;pm", "6–8 pm"),
    ],
)
def test_information_inside_templates_is_kept(wiki, expected):
    g = guide("==Understand==\n" + wiki)
    assert g.sections[0].text == expected
    assert g.unknown_templates == []


def test_unknown_template_is_recorded_not_silently_lost():
    g = guide("==See==\nOpen {{brandnew|5}} days")
    assert g.unknown_templates == ["brandnew"]


def test_region_list_keeps_names_and_descriptions():
    g = guide(
        "==Regions==\n{{Regionlist\n| region1name=[[Agra/Taj|Taj]]\n| region1color=#fff\n"
        "| region1description=The famous tomb\n| region2name=[[Fort]]}}"
    )
    assert g.sections[0].text == "Taj: The famous tomb\nFort"


def test_other_listing_types_count_too():
    g = guide("==Get in==\n{{go|name=Agartala Airport|alt={{IATA|IXA}}|content=Small airport.}}")
    assert g.listings[0].kind == "go"
    assert g.sections[0].text == "Agartala Airport: Small airport."


def test_edit_date_after_the_guide_itself_is_unknown():
    g = guide("==See==\n{{see|name=A|lastedit=2031-01-01}}")
    assert g.listings[0].last_edited is None


def test_place_types_seen_in_real_guides():
    assert guide("{{outlineruralarea}}").kind == "other"
    assert guide("{{extraregion}}").kind == "region"
    assert guide("{{Guidecity}}").quality == "guide"
    assert guide("{{usableairport}}").kind == "airport"


@pytest.mark.parametrize(
    ("wiki", "expected"),
    [
        ("Sawantwadi''' is green", "Sawantwadi is green"),
        ("Our Traditions''), that", "Our Traditions), that"),
        ("__NOTOC__\nThe Alps", "The Alps"),
        (
            "see https://a.test/b.png{{Dead link|date=August 2026 |bot=x }} now",
            "see https://a.test/b.png now",
        ),
        ("rock 'n' roll and Ryokan's bath", "rock 'n' roll and Ryokan's bath"),
        ("limit {{mph|30}}", "limit 30 mph"),
        ("the [[Edicts_of_Ashoka]]", "the Edicts of Ashoka"),
        ("{{notice|Closed in winter}}", "Note: Closed in winter"),
    ],
)
def test_stray_markup_is_cleaned(wiki, expected):
    assert guide("==See==\n" + wiki).sections[0].text == expected


def test_unnamed_entry_keeps_its_text_in_the_section():
    g = guide("==Do==\n* {{do|name=|content=Go to the beach}}")
    assert g.listings == []
    assert g.sections[0].text == "- Go to the beach"
