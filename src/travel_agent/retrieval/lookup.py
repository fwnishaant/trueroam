"""Finds stored country facts and climate for the places named in a question."""

import re
from calendar import month_abbr, month_name
from datetime import date
from typing import Literal

from pydantic import BaseModel

from travel_agent.models import PlaceProfile
from travel_agent.providers.search import WebResult
from travel_agent.retrieval.passages import Passage
from travel_agent.store import Store


class Evidence(BaseModel):
    kind: Literal["guide", "fact", "climate", "web", "calculation"]
    title: str
    text: str
    source_url: str
    as_of: date | None
    fetched: date | None = None  # for web pages, whose own date is unknown
    # Set only by the agent: site for web pages, dates_in_text for web pages and guides
    site: Literal["official", "listed", "other"] | None = None
    dates_in_text: list[str] = []  # as written on the page
    country: str = ""  # of a guide, a fact or a climate; unknown for web pages
    inputs: list[int] = []  # for a calculation, the numbers of the evidence it used

    @property
    def date_note(self) -> str:
        if self.inputs:
            return f"calculated from {', '.join(f'[{n}]' for n in self.inputs)}"
        if self.as_of and self.dates_in_text:  # a guide's edit date can be newer than its text
            return (
                f"guide edited {self.as_of}, dates in the text: {', '.join(self.dates_in_text[:3])}"
            )
        if self.as_of:
            # A guide's date is its last edit, not the day its prices were checked.
            return f"{'guide edited' if self.kind == 'guide' else 'as of'} {self.as_of}"
        return f"fetched {self.fetched}, page date unknown" if self.fetched else "date unknown"


_MONTHS = {name: n for names in (month_name, month_abbr) for n, name in enumerate(names) if name}
_MONTHS["Sept"] = 9
_MONTH = "|".join(sorted(_MONTHS, key=len, reverse=True))
_PART = r"(?:(?:early|mid|late)[ -])?"
_MONTH_OR_RANGE = re.compile(
    rf"\bbetween {_PART}(?P<a>{_MONTH})\.? and {_PART}(?P<b>{_MONTH})\b"
    rf"|\b(?P<c>{_MONTH})\.?(?: to | until | through |\s?[-–]\s?){_PART}(?P<d>{_MONTH})\b"
    rf"|\b(?P<e>{_MONTH})\b"
)
_STARTS_WITH_MAY = re.compile(r"(^|[.!?]\s+)May\b(?= (I|we|you|he|she|they|it|my|the)\b)")


def places_in(question: str, titles: dict[str, str]) -> list[str]:
    """Guides named in the question, in order. Capitals must match, and longer names win."""
    # Codes such as "In" for India would match ordinary words.
    longest_first = sorted((t for t in titles if len(t) > 2), key=len, reverse=True)
    names = "|".join(re.escape(t) for t in longest_first)
    found = re.findall(rf"(?<!\w)(?:{names})(?!\w)", question)
    return list(dict.fromkeys(titles[name] for name in found))


def months_in(question: str) -> list[int]:
    """Months named in the question, with ranges such as "November to February" filled in."""
    months: list[int] = []
    for match in _MONTH_OR_RANGE.finditer(_STARTS_WITH_MAY.sub(" ", question)):
        first, last = match["a"] or match["c"], match["b"] or match["d"]
        if first:
            start, end = _MONTHS[first], _MONTHS[last]
            months += [(start - 1 + i) % 12 + 1 for i in range((end - start) % 12 + 1)]
        else:
            months.append(_MONTHS[match["e"]])
    return list(dict.fromkeys(months))


def guides_in(question: str, store: Store) -> list[PlaceProfile]:
    """Beside a basic country, whose towns are not stored, a town elsewhere is left out:
    "Granada, Nicaragua" is not Granada in Spain."""
    places = [store.get_place(title) for title in places_in(question, store.all_titles())]
    named = {place.country for place in places if place.kind == "country"}
    if any(store.is_basic(country) for country in named):
        return [place for place in places if place.country in named]
    return places


def lookup(question: str, store: Store) -> list[Evidence]:
    places = guides_in(question, store)
    months = months_in(question)
    evidence = [item for place in places if (item := climate(place, months))]
    for country in dict.fromkeys(place.country for place in places):
        evidence += country_facts(country, store)
    return evidence


def guide_evidence(passage: Passage) -> Evidence:
    return Evidence(
        kind="guide",
        title=" > ".join(filter(None, [passage.place, passage.section, passage.listing])),
        text=passage.text,
        source_url=passage.source_url,
        as_of=passage.as_of,
        country=passage.country,
    )


def web_evidence(result: WebResult) -> Evidence:
    return Evidence(
        kind="web",
        title=result.title,
        text=result.content,
        source_url=result.url,
        as_of=None,
        fetched=result.fetched_at.date(),
    )


def country_facts(country: str, store: Store) -> list[Evidence]:
    evidence = []
    for fact in store.get_facts(country):
        name = fact.name.replace("_", " ")
        note = f" ({fact.note})" if fact.note else ""
        evidence.append(
            Evidence(
                kind="fact",
                title=f"{country}: {name}",
                text=f"{country} {name}: {fact.value}{note}",
                source_url=fact.source_url,
                as_of=fact.retrieved_at.date(),
                country=country,
            )
        )
    return evidence


def climate(place: PlaceProfile, months: list[int]) -> Evidence | None:
    """Monthly averages, for all twelve months when none is named."""
    if not place.climate:
        return None
    source, by_month = place.climate_source, {m.month: m for m in place.climate}
    lines = [
        f"{place.title}, {place.country}: monthly averages for "
        f"{source.first_day.year} to {source.last_day.year}. "
        "Rainy days are a weather model's estimate and can be too high."
    ]
    for m in (by_month[n] for n in months or range(1, 13) if n in by_month):
        lines.append(
            f"{month_name[m.month]}: average high {m.avg_high_c} °C, average low {m.avg_low_c} °C, "
            f"rain {m.avg_rain_mm} mm, {m.avg_rainy_days} rainy days"
        )
    return Evidence(
        kind="climate",
        title=f"{place.title}: climate",
        text="\n".join(lines),
        source_url=source.source_url,
        as_of=source.retrieved_at.date(),
        country=place.country,
    )
