from datetime import date

from conftest import make_guide

from travel_agent.models import Listing, Section
from travel_agent.retrieval.passages import MAX_CHARS, build_passages


def section(text, path="See", position=0):
    return Section(heading=path, path=path, position=position, text=text)


def test_listing_passage_has_every_detail_and_its_own_date(kyoto):
    p = next(p for p in build_passages(kyoto) if p.listing == "Kinkaku-ji")
    assert "Price: ¥500" in p.text
    assert p.as_of == date(2024, 5, 1)
    assert p.search_text.startswith("Kyoto, Japan > See > Kinkaku-ji\n")


def test_section_passage_uses_the_guide_date(kyoto):
    p = next(p for p in build_passages(kyoto) if p.section == "Overview")
    assert p.as_of == date(2026, 11, 20)
    assert p.source_url == kyoto.source_url


def test_undated_listing_has_no_date(kyoto):
    p = next(p for p in build_passages(kyoto) if p.listing == "Undated")
    assert p.as_of is None


def test_listing_text_includes_all_filled_fields_and_no_empty_ones():
    listing = Listing(
        kind="sleep", name="Inn", other_name="宿", section_path="See", description="Quiet.",
        address="1 Main St", directions="near the station", hours="24h", price="¥5000",
        check_in="15:00", check_out="10:00", phone="+81 1", toll_free="0120", email="a@b.jp",
        url="https://inn.jp",
    )  # fmt: skip
    bare_listing = Listing(kind="see", name="X", section_path="See")
    guide = make_guide(sections=[], listings=[listing, bare_listing])
    full, bare = (p.text for p in build_passages(guide))
    assert full == (
        "Inn (宿)\nQuiet.\nType: sleep\nAddress: 1 Main St\nDirections: near the station\n"
        "Hours: 24h\nPrice: ¥5000\nCheck-in: 15:00\nCheck-out: 10:00\nPhone: +81 1\n"
        "Toll-free: 0120\nEmail: a@b.jp\nWebsite: https://inn.jp"
    )
    assert bare == "X\nType: see"


def test_listing_line_is_removed_from_the_section_only_when_identical():
    text = "- Kinkaku-ji: Golden temple.\n- Kinkaku-ji annex: Closed.\nWear socks."
    listing = Listing(
        kind="see", name="Kinkaku-ji", description="Golden temple.", section_path="See"
    )
    passages = build_passages(make_guide(sections=[section(text)], listings=[listing]))
    sections = [p for p in passages if p.listing is None]
    assert [p.text for p in sections] == ["- Kinkaku-ji annex: Closed.\nWear socks."]


def test_section_with_only_listings_makes_no_section_passage():
    listing = Listing(kind="see", name="Gate", section_path="See")
    passages = build_passages(make_guide(sections=[section("- Gate")], listings=[listing]))
    assert [p.listing for p in passages] == ["Gate"]


def test_long_text_is_split_without_losing_words():
    long_line = ("This is a long sentence about trains. " * 100)[:3344]
    unbroken = "x" * 3000
    original = "\n".join(["word " * 19 + "lines"] * 40 + [long_line, unbroken])
    parts = build_passages(make_guide(sections=[section(original)], listings=[]))
    assert all(0 < len(p.text) <= MAX_CHARS for p in parts)
    assert "".join("".join(p.text for p in parts).split()) == "".join(original.split())


def test_long_listing_is_split_and_every_part_names_it():
    listing = Listing(
        kind="see", name="Fort", section_path="See", price="₹50", description="Big walls. " * 200
    )
    parts = build_passages(make_guide(sections=[], listings=[listing]))
    assert len(parts) > 1
    assert all(p.listing == "Fort" and "> Fort\n" in p.search_text for p in parts)
    assert all(len(p.text) <= MAX_CHARS for p in parts)
    assert "Price: ₹50" in parts[-1].text


def test_repeated_section_paths_get_different_ids():
    sections = [section("One."), section("Two.", position=1)]
    ids = [p.id for p in build_passages(make_guide(sections=sections, listings=[]))]
    assert ids == ["18579:s0:0", "18579:s1:0"]


def test_disambiguation_pages_make_no_passages():
    assert build_passages(make_guide(is_disambiguation=True)) == []
