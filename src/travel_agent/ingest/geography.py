"""Works out which country each guide belongs to, by following its parent links."""

import re
from collections.abc import Collection, Mapping
from typing import Literal

from pydantic import BaseModel

Problem = Literal["missing_parent", "loop", "no_country"]

_COMMENT = re.compile(r"<!--.*?-->", re.S)
_PARENT = re.compile(r"\{\{\s*ispartof\s*\|\s*([^}|]+)", re.I)


class Assignment(BaseModel):
    country_of: dict[str, str] = {}
    problems: dict[str, Problem] = {}


def read_parent(wikitext: str) -> str | None:
    match = _PARENT.search(_COMMENT.sub("", wikitext))
    return match[1].replace("_", " ").strip() if match else None


def resolve_title(title: str, redirects: Mapping[str, str]) -> str:
    """Follow redirects to the final title. Wiki titles ignore the case of the first letter."""
    seen: set[str] = set()
    while True:
        title = title.split("#")[0].replace("_", " ").strip()
        title = title[:1].upper() + title[1:]
        if title in seen or title not in redirects:
            return title
        seen.add(title)
        title = redirects[title]


def assign_countries(
    parents: Mapping[str, str | None],
    redirects: Mapping[str, str],
    countries: Collection[str],
) -> Assignment:
    result = Assignment()
    for title in parents:
        outcome = _follow(title, parents, redirects, countries)
        if outcome in ("missing_parent", "loop", "no_country"):
            result.problems[title] = outcome
        else:
            result.country_of[title] = outcome
    return result


def _follow(
    title: str,
    parents: Mapping[str, str | None],
    redirects: Mapping[str, str],
    countries: Collection[str],
) -> str:
    seen: set[str] = set()
    while title not in countries:
        if title in seen:
            return "loop"
        if title not in parents:
            return "missing_parent"
        seen.add(title)
        parent = parents[title]
        if parent is None:
            return "no_country"
        title = resolve_title(parent, redirects)
    return title
