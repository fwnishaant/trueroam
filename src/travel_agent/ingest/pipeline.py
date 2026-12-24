"""Runs the guide steps in order."""

import re
from collections.abc import Collection, Iterable, Mapping
from pathlib import Path
from urllib.parse import quote

import yaml
from pydantic import BaseModel

from travel_agent.ingest.dump import RawPage
from travel_agent.ingest.geography import (
    Assignment,
    Problem,
    assign_countries,
    read_parent,
    resolve_title,
)
from travel_agent.ingest.wikitext import parse_guide
from travel_agent.models import StoredGuide

_COUNTRY = re.compile(r"\{\{\s*(stub|outline|usable|guide|star)\s*country\s*[|}]", re.I)
_DISAMBIGUATION = re.compile(r"\{\{\s*disamb(iguation)?\s*[|}]", re.I)


class ConfigError(Exception):
    """config/countries.yaml names something that cannot be used."""


class BuildResult(BaseModel):
    guides: dict[str, list[StoredGuide]]
    problems: dict[str, Problem]


def load_countries(path: Path) -> dict[str, list[str]]:
    """Country names, each with its featured places."""
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_parent_overrides(path: Path) -> dict[str, str]:
    """Checked parents for guides whose own parent link is unclear."""
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def source_url(title: str, revision_id: int) -> str:
    """A permanent link to the exact version we read."""
    name = quote(title.replace(" ", "_"), safe="/,()'!:")
    return f"https://en.wikivoyage.org/w/index.php?title={name}&oldid={revision_id}"


def _split(pages: Iterable[RawPage]) -> tuple[dict[str, RawPage], dict[str, str]]:
    articles, redirects = {}, {}
    for page in pages:
        if page.redirect_to:
            redirects[page.title] = page.redirect_to
        else:
            articles[page.title] = page
    return articles, redirects


def _assign(
    articles: Mapping[str, RawPage],
    redirects: Mapping[str, str],
    countries: Collection[str],
    overrides: Mapping[str, str],
) -> Assignment:
    parents = {title: read_parent(page.wikitext) for title, page in articles.items()}
    parents |= {title: parent for title, parent in overrides.items() if title in articles}
    unclear = {t for t, page in articles.items() if _DISAMBIGUATION.search(page.wikitext)}
    return assign_countries(parents, redirects, set(countries), unclear)


def _other_titles(redirects: Mapping[str, str]) -> dict[str, list[str]]:
    others: dict[str, list[str]] = {}
    for old in sorted(redirects):
        others.setdefault(resolve_title(old, redirects), []).append(old)
    return others


def basic_countries(
    pages: Iterable[RawPage],
    full: Collection[str],
    parent_overrides: Mapping[str, str] | None = None,
) -> list[str]:
    """Pages with a country template that are neither a full country nor stored with one."""
    articles, redirects = _split(pages)
    stored = _assign(articles, redirects, full, parent_overrides or {}).country_of
    return sorted(
        title
        for title, page in articles.items()
        if title not in stored and _COUNTRY.search(page.wikitext)
    )


def build_basic(
    pages: Iterable[RawPage],
    wikidata_ids: Mapping[int, str],
    full: Collection[str],
    parent_overrides: Mapping[str, str] | None = None,
) -> list[StoredGuide]:
    """Each other country's own guide, without its places."""
    pages = list(pages)
    names = set(basic_countries(pages, full, parent_overrides))
    others = _other_titles({p.title: p.redirect_to for p in pages if p.redirect_to})
    return [
        StoredGuide(
            **parse_guide(page).model_dump(),
            country=page.title,
            wikidata_id=wikidata_ids.get(page.page_id),
            source_url=source_url(page.title, page.revision_id),
            other_titles=others.get(page.title, []),
        )
        for page in pages
        if page.title in names and not page.redirect_to
    ]


def build_guides(
    countries: Mapping[str, list[str]],
    pages: Iterable[RawPage],
    wikidata_ids: Mapping[int, str],
    parent_overrides: Mapping[str, str] | None = None,
) -> BuildResult:
    articles, redirects = _split(pages)
    overrides = parent_overrides or {}
    assignment = _assign(articles, redirects, countries, overrides)
    other_titles = _other_titles(redirects)
    featured = {
        resolve_title(place, redirects): (place, country)
        for country, places in countries.items()
        for place in places
    }

    guides: dict[str, list[StoredGuide]] = {country: [] for country in countries}
    for title, country in assignment.country_of.items():
        if title not in articles:
            continue
        page = articles[title]
        parsed = parse_guide(page)
        parsed.parent = overrides.get(title, parsed.parent)
        guides[country].append(
            StoredGuide(
                **parsed.model_dump(),
                country=country,
                wikidata_id=wikidata_ids.get(page.page_id),
                featured=title in featured,
                source_url=source_url(title, page.revision_id),
                other_titles=other_titles.get(title, []),
            )
        )

    ready = {
        (g.title, g.country)
        for group in guides.values()
        for g in group
        if g.kind is not None and not g.is_disambiguation
    }
    for title, (place, country) in featured.items():
        if (title, country) not in ready:
            raise ConfigError(
                f"{place} is not a destination guide in {country}. "
                "Use the exact title of its Wikivoyage guide in config/countries.yaml."
            )
    return BuildResult(guides=guides, problems=assignment.problems)
