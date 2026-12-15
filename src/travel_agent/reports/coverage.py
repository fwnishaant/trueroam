"""How complete and how fresh the stored guides are."""

import random
from collections import Counter
from collections.abc import Collection, Iterable
from datetime import date
from typing import Literal

from pydantic import BaseModel

from travel_agent.models import PlaceProfile
from travel_agent.store import Store

EXPECTED = (
    "Understand", "Get in", "Get around", "See", "Do", "Buy", "Eat", "Drink", "Sleep",
)  # fmt: skip
LIMITED_WORDS = 300
OLD_YEARS = 3
CHECKED_FIELDS = (
    "price", "hours", "address", "directions", "other_name", "phone", "email", "check_in",
    "last_edited", "lat", "description",
)  # fmt: skip


class PlaceCoverage(BaseModel):
    level: Literal["good", "partial", "limited"]
    missing: list[str]
    words: int
    old_listings: int
    undated_listings: int


class SpotValue(BaseModel, frozen=True):
    place: str
    item: str
    field: str
    value: str
    source_url: str


def top_sections(place: PlaceProfile) -> set[str]:
    return {section.path.split(" > ")[0] for section in place.sections}


def district_sections(places: Iterable[PlaceProfile]) -> dict[str, set[str]]:
    """Sections found in each city's district guides, such as Kyoto/Higashiyama."""
    found: dict[str, set[str]] = {}
    for place in places:
        city, slash, _ = place.title.partition("/")
        if slash:
            found.setdefault(city, set()).update(top_sections(place))
    return found


def is_old(edited: date, today: date) -> bool:
    return (edited.year + OLD_YEARS, edited.month, edited.day) < (
        today.year,
        today.month,
        today.day,
    )


def assess(
    place: PlaceProfile, today: date, district_sections: Collection[str] = ()
) -> PlaceCoverage:
    """`district_sections` are section names found in the guides for a city's districts."""
    words = sum(len(section.text.split()) for section in place.sections)
    present = top_sections(place) | set(district_sections)
    missing = [name for name in EXPECTED if name not in present]
    dates = [listing.last_edited for listing in place.listings]
    if words < LIMITED_WORDS:
        level = "limited"
    else:
        level = "partial" if len(missing) >= 2 else "good"
    return PlaceCoverage(
        level=level,
        missing=missing,
        words=words,
        old_listings=sum(d is not None and is_old(d, today) for d in dates),
        undated_listings=dates.count(None),
    )


def sample_values(places: list[PlaceProfile], count: int, seed: int) -> list[SpotValue]:
    """Random stored values, one per listing at most, for checking against their sources."""
    chooser = random.Random(seed)
    candidates = [(p, i, x) for p in places for i, x in enumerate(p.listings)]
    chooser.shuffle(candidates)
    values = []
    for place, number, listing in candidates:
        filled = [f for f in CHECKED_FIELDS if getattr(listing, f) is not None]
        if filled:
            field = chooser.choice(filled)
            values.append(
                SpotValue(
                    place=place.title,
                    item=f"{listing.name} (entry {number + 1})",
                    field=field,
                    value=str(getattr(listing, field)),
                    source_url=place.source_url,
                )
            )
        if len(values) == count:
            break
    return values


def coverage_report(store: Store, countries: dict[str, list[str]], today: date) -> str:
    lines = [
        "# Phase 1 coverage report",
        "",
        f"Created {today}. A guide is *limited* under {LIMITED_WORDS} words, *partial* with two or "
        f"more main sections missing, and otherwise *good*. Listings not edited for {OLD_YEARS} "
        "years are old.",
        "",
        "| Country | Guides | Good | Partial | Limited | Listings | Old | No edit date |",
        "|---|---|---|---|---|---|---|---|",
    ]
    featured_rows, gaps = [], []
    unsaved: Counter[str] = Counter()
    templates: Counter[str] = Counter()
    for country in countries:
        places = [store.get_place(p.title) for p in store.list_places(country)]
        in_districts = district_sections(places)
        for place in places:
            unsaved.update(place.unsaved_fields)
            templates.update(place.unknown_templates)
        results = [(p, assess(p, today, in_districts.get(p.title, ()))) for p in places]
        levels = Counter(result.level for _, result in results)
        listings = sum(len(p.listings) for p in places)
        old = sum(result.old_listings for _, result in results)
        undated = sum(result.undated_listings for _, result in results)
        lines.append(
            f"| {country} | {len(places)} | {levels['good']} | {levels['partial']} | "
            f"{levels['limited']} | {listings:,} | {old:,} | {undated:,} |"
        )
        missing = Counter(name for _, result in results for name in result.missing)
        common = ", ".join(f"{name} ({count})" for name, count in missing.most_common(4))
        no_place = sum(p.lat is None for p in places)
        gaps.append(f"- **{country}:** most often missing: {common}. No coordinates: {no_place}.")
        featured_rows += [
            f"| {p.title} | {country} | {r.level} | {', '.join(r.missing) or 'None'} | "
            f"{len(p.climate)}/12 |"
            for p, r in results
            if p.featured
        ]
    lines += ["", "## Gaps", "", *gaps, "", "## Featured places", ""]
    lines += [
        "| Place | Country | Level | Missing sections | Climate months |",
        "|---|---|---|---|---|",
    ]
    lines += featured_rows

    def counted(counts: Counter[str]) -> str:
        return ", ".join(f"{name} ({count:,})" for name, count in counts.most_common()) or "None"

    lines += ["", "## In the source but not saved", ""]
    lines += [f"- **Listing fields, with entries affected:** {counted(unsaved)}"]
    lines += [f"- **Unknown templates, with guides affected:** {counted(templates)}"]

    version, details = store.last_run("guides") or ("unknown", {})
    problems = details.get("parent_problems", {})
    lines += ["", "## Guides left out because of a broken parent link", ""]
    lines += [f"- {title}: {problem.replace('_', ' ')}" for title, problem in problems.items()]
    lines += ["" if problems else "None.", f"Wikivoyage dump: {version}", ""]
    return "\n".join(lines)


def spot_check_sheet(values: list[SpotValue], seed: int) -> str:
    def cell(text: str) -> str:
        return text.replace("|", "\\|").replace("\n", " ")

    rows = [
        f"| {n} | {cell(v.place)} | {cell(v.item)} | {v.field} | {cell(v.value[:160])} | "
        f"[source]({v.source_url}) | |"
        for n, v in enumerate(values, 1)
    ]
    return "\n".join(
        [
            "# Phase 1 spot check",
            "",
            f"{len(values)} stored values chosen at random (seed {seed}), to compare with the "
            "exact guide version they came from.",
            "",
            "| # | Place | Entry | Field | Stored value | Source | Match |",
            "|---|---|---|---|---|---|---|",
            *rows,
            "",
        ]
    )
