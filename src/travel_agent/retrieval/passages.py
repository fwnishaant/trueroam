"""Splits a guide into short passages that can be searched and cited."""

import re
from datetime import date

from pydantic import BaseModel

from travel_agent.models import Listing, StoredGuide

MAX_CHARS = 1200
_SENTENCE_END = re.compile(r"[.!?]\s|。")
_DETAILS = {
    "kind": "Type", "address": "Address", "directions": "Directions", "hours": "Hours",
    "price": "Price", "check_in": "Check-in", "check_out": "Check-out", "phone": "Phone",
    "toll_free": "Toll-free", "email": "Email", "url": "Website",
}  # fmt: skip


class Passage(BaseModel):
    id: str
    page_id: int
    place: str
    country: str
    section: str
    listing: str | None = None
    text: str
    search_text: str
    source_url: str
    as_of: date | None


def build_passages(guide: StoredGuide) -> list[Passage]:
    if guide.is_disambiguation:
        return []
    # Sections repeat each listing without its price or hours, so drop the shorter copy.
    copies = {(x.section_path, _listing_line(x)) for x in guide.listings}
    passages = []
    for section in guide.sections:
        lines = [x for x in section.text.split("\n") if (section.path, x) not in copies]
        passages += _passages(
            guide, f"s{section.position}", section.path, None, lines, guide.revised_at.date()
        )
    for number, listing in enumerate(guide.listings):
        lines = _listing_text(listing).split("\n")
        passages += _passages(
            guide, f"l{number}", listing.section_path, listing.name, lines, listing.last_edited
        )
    return passages


def _passages(
    guide: StoredGuide,
    key: str,
    section: str,
    listing: str | None,
    lines: list[str],
    as_of: date | None,
) -> list[Passage]:
    title = " > ".join(filter(None, [f"{guide.title}, {guide.country}", section, listing]))
    return [
        Passage(
            id=f"{guide.page_id}:{key}:{part}",
            page_id=guide.page_id,
            place=guide.title,
            country=guide.country,
            section=section,
            listing=listing,
            text=text,
            search_text=f"{title}\n{text}",
            source_url=guide.source_url,
            as_of=as_of,
        )
        for part, text in enumerate(_pack(lines))
    ]


def _listing_line(listing: Listing) -> str:
    """The listing as it appears in the section text."""
    return f"- {listing.name}" + (f": {listing.description}" if listing.description else "")


def _listing_text(listing: Listing) -> str:
    name = listing.name + (f" ({listing.other_name})" if listing.other_name else "")
    details = [f"{label}: {getattr(listing, field)}" for field, label in _DETAILS.items()
               if getattr(listing, field)]  # fmt: skip
    return "\n".join(filter(None, [name, listing.description, *details]))


def _pack(lines: list[str]) -> list[str]:
    """Join whole lines into texts of at most MAX_CHARS."""
    texts: list[str] = []
    for piece in (p for line in lines for p in _split(line) if p.strip()):
        if texts and len(texts[-1]) + 1 + len(piece) <= MAX_CHARS:
            texts[-1] += f"\n{piece}"
        else:
            texts.append(piece)
    return texts


def _split(line: str) -> list[str]:
    """Cut a long line at the last sentence end, else the last space, else anywhere."""
    pieces = []
    while len(line) > MAX_CHARS:
        window = line[:MAX_CHARS]
        ends = [m.end() for m in _SENTENCE_END.finditer(window)]
        cut = ends[-1] if ends else window.rfind(" ") + 1 or MAX_CHARS
        pieces.append(line[:cut].rstrip())
        line = line[cut:]
    return [*pieces, line]
