"""Reads the Wikivoyage dump files without loading them whole."""

import bz2
import gzip
import re
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from xml.etree.ElementTree import iterparse

from pydantic import BaseModel

# One row of page_props: (page, 'name', 'value', sort key)
_WIKIDATA_ROW = re.compile(r"\((\d+),'wikibase_item','(Q\d+)',")


class RawPage(BaseModel):
    page_id: int
    title: str
    revision_id: int
    revised_at: datetime
    redirect_to: str | None = None
    wikitext: str


def iter_pages(path: Path) -> Iterator[RawPage]:
    """Yield articles and redirects. Talk, user and other pages are skipped."""
    with bz2.open(path, "rb") as file:
        events = iterparse(file, events=("start", "end"))
        _, root = next(events)
        ns = root.tag.removesuffix("mediawiki")
        for event, page in events:
            if event != "end" or page.tag != f"{ns}page":
                continue
            if page.findtext(f"{ns}ns") == "0":
                redirect = page.find(f"{ns}redirect")
                revision = page.find(f"{ns}revision")
                yield RawPage(
                    page_id=int(page.findtext(f"{ns}id")),
                    title=page.findtext(f"{ns}title"),
                    revision_id=int(revision.findtext(f"{ns}id")),
                    revised_at=revision.findtext(f"{ns}timestamp"),
                    redirect_to=redirect.get("title") if redirect is not None else None,
                    wikitext=revision.findtext(f"{ns}text") or "",
                )
            root.clear()


def read_wikidata_ids(path: Path) -> dict[int, str]:
    """Map page IDs to Wikidata IDs."""
    ids: dict[int, str] = {}
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as file:
        for line in file:
            if line.startswith("INSERT INTO"):
                ids.update((int(page), item) for page, item in _WIKIDATA_ROW.findall(line))
    return ids
