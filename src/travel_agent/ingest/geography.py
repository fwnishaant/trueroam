"""Works out which country each guide belongs to, by following its parent links."""

import re
from collections.abc import Collection, Mapping
from typing import Literal, get_args

from pydantic import BaseModel

Problem = Literal["missing_parent", "loop", "ambiguous_parent", "no_country"]

_COMMENT = re.compile(r"<!--.*?-->", re.S)
# Zero-width and text-direction marks, which Wikivoyage ignores in titles.
_INVISIBLE = re.compile("[\u200b-\u200f\u202a-\u202e\u2060\ufeff]")
_PARENT = re.compile(r"\{\{\s*ispartof\s*\|\s*([^}|]+)", re.I)


class Assignment(BaseModel):
    country_of: dict[str, str] = {}
    problems: dict[str, Problem] = {}


def clean_title(title: str) -> str:
    return _INVISIBLE.sub("", title).replace("_", " ").strip()


def read_parent(wikitext: str) -> str | None:
    match = _PARENT.search(_COMMENT.sub("", wikitext))
    return clean_title(match[1]) if match else None


def resolve_title(title: str, redirects: Mapping[str, str]) -> str:
    """Follow redirects to the final title. Wiki titles ignore the case of the first letter."""
    seen: set[str] = set()
    while True:
        title = clean_title(title.split("#")[0])
        title = title[:1].upper() + title[1:]
        if title in seen or title not in redirects:
            return title
        seen.add(title)
        title = redirects[title]


def assign_countries(
    parents: Mapping[str, str | None],
    redirects: Mapping[str, str],
    countries: Collection[str],
    disambiguations: Collection[str] = (),
) -> Assignment:
    result = Assignment()
    for title in parents:
        outcome = _follow(title, parents, redirects, countries, disambiguations)
        if outcome in get_args(Problem):
            result.problems[title] = outcome
        else:
            result.country_of[title] = outcome
    return result


def _follow(
    title: str,
    parents: Mapping[str, str | None],
    redirects: Mapping[str, str],
    countries: Collection[str],
    disambiguations: Collection[str],
) -> str:
    seen: set[str] = set()
    while title not in countries:
        if title in seen:
            return "loop"
        if title not in parents:
            return "missing_parent"
        parent = parents[title]
        if parent is None:
            return "ambiguous_parent" if seen and title in disambiguations else "no_country"
        seen.add(title)
        title = resolve_title(parent, redirects)
    return title
