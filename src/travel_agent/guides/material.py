"""Code gathers each part of a place's guide and manual from the store. No AI."""

import re
from calendar import month_name
from typing import Literal

from pydantic import BaseModel

from travel_agent.agent.write import ENTRY_WORDS
from travel_agent.models import PlaceProfile, StoredGuide
from travel_agent.retrieval.lookup import Evidence, climate, country_facts, guide_evidence
from travel_agent.retrieval.passages import Passage, build_passages
from travel_agent.store import Store

Part = Literal[
    "overview", "best_months", "sights", "food", "stay",
    "checklist", "entry", "arrival", "getting_around", "money", "connect", "customs", "safety",
    "health", "emergency",
]  # fmt: skip
PARTS_GUIDE: list[Part] = ["overview", "best_months", "sights", "food", "stay"]
PARTS_MANUAL: list[Part] = [
    "checklist", "entry", "arrival", "getting_around", "money", "connect", "customs", "safety",
    "health", "emergency",
]  # fmt: skip
PART_LETTERS = 2_500  # keeps a whole guide inside one writer call
LIMITED_LETTERS = 3_000  # less guide text than this is "Limited information"

# The guide sections each part is written from, by their top heading.
SECTIONS: dict[str, Part] = {
    "overview": "overview", "understand": "overview", "see": "sights", "do": "sights",
    "eat": "food", "drink": "food", "sleep": "stay", "get in": "arrival",
    "get around": "getting_around", "buy": "money", "connect": "connect", "respect": "customs",
    "stay safe": "safety", "stay healthy": "health",
    # Some pages join two headings.
    "see and do": "sights", "see & do": "sights", "eat and drink": "food", "eat & drink": "food",
    "get in and around": "arrival", "fees and permits": "money", "fees": "money",
}  # fmt: skip
FACTS: dict[str, Part] = {
    "currency": "money", "plug type": "connect", "voltage": "connect", "calling code": "connect",
    "emergency number": "emergency",
}  # fmt: skip


# Border rules, whose text does not always say "visa": arrival cards, e-visa airports, duty-free.
_BORDER_HEADING = re.compile(
    r"^get in > .*(visa|entry|customs|immigration|restrictions|requirements)", re.IGNORECASE
)
_ENTRY_BOX = "Entry restriction:"  # Wikivoyage's warning box
FROM_COUNTRY: list[Part] = ["customs", "safety", "health"]


class Material(BaseModel):
    place: str
    country: str
    kind: Literal["place", "country"]
    parts: dict[Part, list[Evidence]]
    limited: bool


def gather(title: str, store: Store) -> Material | None:
    place = store.get_place(title)
    if place is None:
        return None
    parts = _sections(place)
    country = store.get_place(place.country) if place.kind != "country" else None
    if country:  # a city guide rarely repeats the country's customs, safety and health
        from_country = _sections(country)
        for part in FROM_COUNTRY:
            parts[part] = parts[part] or from_country[part]
    if item := climate(place, []):
        parts["best_months"].append(item.model_copy(update={"text": item.text + _extremes(place)}))
    for fact in country_facts(place.country, store):
        if part := FACTS.get(fact.title.split(": ", 1)[1]):
            parts[part].append(fact)
    return Material(
        place=place.title,
        country=place.country,
        kind="country" if place.kind == "country" else "place",
        parts=parts,
        limited=sum(len(s.text) for s in place.sections) < LIMITED_LETTERS,
    )


def _sections(place: StoredGuide) -> dict[Part, list[Evidence]]:
    parts: dict[Part, list[Evidence]] = {p: [] for p in [*PARTS_GUIDE, *PARTS_MANUAL]}
    # Guides never show border rules. Other text that speaks of visas only fills what is left.
    for passage in sorted(build_passages(place), key=lambda p: bool(ENTRY_WORDS.search(p.text))):
        if about_border(passage):
            continue
        part = SECTIONS.get(passage.section.split(" > ")[0].strip().lower())
        size = sum(len(e.text) for e in parts[part]) if part else 0
        if part and size + len(passage.text) <= PART_LETTERS:
            parts[part].append(guide_evidence(passage))
    return parts


def about_border(passage: Passage) -> bool:
    return bool(_BORDER_HEADING.search(passage.section)) or _ENTRY_BOX in passage.text


def _extremes(place: PlaceProfile) -> str:
    """Worked out in code, so the writer never compares twelve months itself."""
    months = place.climate
    high = max(months, key=lambda m: m.avg_high_c)
    low = min(months, key=lambda m: m.avg_low_c)
    dry = min(months, key=lambda m: m.avg_rain_mm)
    wet = max(months, key=lambda m: m.avg_rain_mm)
    name = month_name
    return (
        f"\nWarmest month (highest average high): {name[high.month]}, {high.avg_high_c} °C."
        f"\nCoolest month (lowest average low): {name[low.month]}, {low.avg_low_c} °C."
        f"\nDriest month (least rain): {name[dry.month]}, {dry.avg_rain_mm} mm."
        f"\nWettest month (most rain): {name[wet.month]}, {wet.avg_rain_mm} mm."
    )
