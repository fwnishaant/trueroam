"""Turns a Wikivoyage guide into clean sections and structured listings."""

import html
import re
from collections.abc import Callable
from datetime import date

import mwparserfromhell
from mwparserfromhell.nodes import (
    Comment,
    ExternalLink,
    Heading,
    HTMLEntity,
    Tag,
    Template,
    Text,
    Wikilink,
)
from mwparserfromhell.wikicode import Wikicode

from travel_agent.ingest.dump import RawPage
from travel_agent.models import Listing, ParsedGuide, Section

LISTINGS = {"see", "do", "buy", "eat", "drink", "sleep", "go", "learn", "event", "listing"}
UNITS = {
    "km": "km", "m": "m", "meter": "m", "metre": "m", "mm": "mm", "mi": "mi", "ft": "ft",
    "feet": "ft", "c": "°C", "f": "°F", "km2": "km²", "m2": "m²", "sqm": "m²", "ft2": "sq ft",
    "sqft": "sq ft", "sqmi": "sq mi", "squaremile": "sq mi", "acre": "acres", "ha": "ha",
    "kg": "kg", "km/h": "km/h", "mph": "mph",
}  # fmt: skip
CURRENCIES = {
    "jpy", "inr", "thb", "usd", "eur", "gbp", "aud", "cad", "cny", "hkd", "krw", "sgd",
    "myr", "idr", "vnd", "lkr", "npr", "chf", "nzd", "rub", "twd", "aed", "bdt",
}  # fmt: skip
# Templates whose first value is the visible text.
FIRST_VALUE = {"station", "phone", "iata", "nowrap", "center", "ili", "frac", "ipa", "quote"}
# Boxes whose text matters, with the words put in front of it.
BOXES = {
    "warningbox": "Warning: ",
    "cautionbox": "Caution: ",
    "disclaimerbox": "Note: ",
    "visarestriction": "Entry restriction: ",
    "notice": "Note: ",
    "obsolete": "Possibly outdated: ",
}
# Templates that only affect layout, navigation or maintenance.
IGNORED = {
    "ispartof", "pagebanner", "geo", "mapframe", "mapshape", "mapshapes", "mapmask", "routebox",
    "flag", "stdcolor", "rint", "climate chart", "unesco", "unesco world heritage site",
    "dead link", "see also", "seealso", "confused", "main", "related", "isbn", "extraregion",
    "relatedwikipedia", "relatedcommonscat", "legend", "otheruses", "other uses", "otheruse",
    "printdistricts", "seedistricts", "cbignore", "style", "multiple image", "hasdocent",
    "anchor", "populationof", "hatnote", "about", "redirect", "clear", "cite web", "quickbar",
    "ramadandates", "pbri", "movetocity", "also", "column-width", "merge from", "disamb",
    "routebox entry", "exchange rates", "contains meitei text",
}  # fmt: skip
DROPPED_TAGS = {"ref", "gallery", "table", "references", "math", "timeline", "templatestyles"}
DROPPED_LINKS = ("file:", "image:", "category:")
JOINERS = {"to", "by", "and", "or", "x", "-", "–", "+"}

_STATUS = re.compile(r"^(outline|usable|guide|star|stub|informative)\s*([a-z ]+)$")
_PLACE_KINDS = {"country", "region", "city", "district", "park", "airport"}


def parse_guide(page: RawPage) -> ParsedGuide:
    code = mwparserfromhell.parse(page.wikitext)
    guide = ParsedGuide(
        page_id=page.page_id,
        title=page.title,
        revision_id=page.revision_id,
        revised_at=page.revised_at,
    )
    unknown: set[str] = set()
    _read_place_details(code, guide)

    headings: list[tuple[int, str]] = []
    for part in code.get_sections(flat=True, include_lead=True, include_headings=True):
        heading = next((n for n in part.nodes[:1] if isinstance(n, Heading)), None)
        if heading is not None:
            title = _render(heading.title, unknown)
            headings = [h for h in headings if h[0] < heading.level]
            headings.append((heading.level, title))
            part.remove(heading)
        path = " > ".join(h[1] for h in headings) or "Overview"
        for template in part.filter_templates(recursive=True):
            if _name(template) in LISTINGS:
                listing = _read_listing(template, path, page.revised_at.date(), unknown)
                if listing:
                    guide.listings.append(listing)
        text = _render(part, unknown)
        if text:
            guide.sections.append(
                Section(
                    heading=headings[-1][1] if headings else "Overview",
                    path=path,
                    position=len(guide.sections),
                    text=text,
                )
            )
    guide.unknown_templates = sorted(unknown)
    return guide


def _name(template: Template) -> str:
    raw = re.sub(r"<!--.*?-->", "", str(template.name), flags=re.S)
    return " ".join(raw.replace("_", " ").split()).lower()


def _read_place_details(code: Wikicode, guide: ParsedGuide) -> None:
    for template in code.filter_templates(recursive=False):
        name = _name(template)
        if name == "ispartof" and template.has(1):
            parent = str(template.get(1).value).replace("_", " ").strip()
            guide.parent = parent or None
        elif name == "geo" and template.has(1) and template.has(2):
            guide.lat, guide.lon = _coordinates(template.get(1).value, template.get(2).value)
        elif name in {"disamb", "disambiguation"}:
            guide.is_disambiguation = True
        elif name == "extraregion":
            guide.kind = "region"
        elif match := _STATUS.match(name):
            kind = match[2].strip()
            guide.quality = match[1]
            guide.kind = kind if kind in _PLACE_KINDS else "other"


def _coordinates(lat: object, lon: object) -> tuple[float | None, float | None]:
    try:
        a, b = float(str(lat).strip()), float(str(lon).strip())
    except ValueError:
        return None, None
    return (a, b) if -90 <= a <= 90 and -180 <= b <= 180 else (None, None)


def _read_listing(
    template: Template, path: str, guide_date: date, unknown: set[str]
) -> Listing | None:
    def value(key: str) -> str | None:
        return _render(template.get(key).value, unknown) or None if template.has(key) else None

    name = value("name")
    if not name:
        return None
    lat, lon = _coordinates(value("lat"), value("long"))
    return Listing(
        kind=_name(template),
        name=name,
        section_path=path,
        description=value("content") or value("description"),
        address=value("address"),
        hours=value("hours"),
        price=value("price"),
        lat=lat,
        lon=lon,
        url=value("url"),
        phone=value("phone"),
        wikidata_id=value("wikidata"),
        last_edited=_edit_date(value("lastedit"), guide_date),
    )


def _edit_date(text: str | None, guide_date: date) -> date | None:
    try:
        edited = date.fromisoformat(text or "")
    except ValueError:
        return None
    return edited if edited <= guide_date else None


def _render(code: Wikicode | None, unknown: set[str]) -> str:
    """Readable text, with markup removed and the information inside templates kept."""
    text = html.unescape(_raw(code, unknown)).replace("\xa0", " ")
    text = re.sub(r"\{\{[^{}]*\}\}", "", text)  # a template swallowed by a bare web address
    text = re.sub(r"'{2,}|__[A-Z]+__", "", text)  # unclosed bold or italics, page switches
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _raw(code: Wikicode | None, unknown: set[str]) -> str:
    return "".join(_node(node, unknown) for node in code.nodes) if code is not None else ""


def _node(node: object, unknown: set[str]) -> str:
    match node:
        case Text():
            return str(node)
        case HTMLEntity():
            return node.normalize() or ""
        case Comment():
            return ""
        case Heading():
            return f"\n{_raw(node.title, unknown)}\n"
        case Wikilink():
            target = str(node.title).strip()
            if target.lower().startswith(DROPPED_LINKS):
                return ""
            return _raw(node.text, unknown) if node.text else target.lstrip(":").replace("_", " ")
        case ExternalLink():
            return _raw(node.title, unknown) if node.title or node.brackets else str(node.url)
        case Tag():
            return _tag(node, unknown)
        case Template():
            return _template(node, unknown)
        case _:
            return ""


def _tag(tag: Tag, unknown: set[str]) -> str:
    name = str(tag.tag).strip().lower()
    if name in DROPPED_TAGS:
        return ""
    if name == "br":
        return "\n"
    if name == "li" and tag.wiki_markup:
        return "- "
    return _raw(tag.contents, unknown)


def _template(template: Template, unknown: set[str]) -> str:
    name = _name(template)

    def value(key: str | int) -> str:
        return _render(template.get(key).value, unknown) if template.has(key) else ""

    def labelled(*names: str) -> str:
        pairs = [(label, value(i)) for i, label in enumerate(names, 1)]
        return "; ".join(f"{label}: {text}" for label, text in pairs if text)

    renderers: dict[str, Callable[[], str]] = {
        "convert": lambda: _measurement(template, value),
        "cvt": lambda: _measurement(template, value),
        "currency": lambda: f"{value(2)} {value(1)}",
        "marker": lambda: value("name"),
        "lang": lambda: value(2),
        "time": lambda: "–".join(filter(None, (value(1), value(2)))),
        "infobox": lambda: ": ".join(filter(None, (value(1), value(2)))),
        "sleeppricerange": lambda: labelled("Budget", "Mid-range", "Splurge"),
        "eatpricerange": lambda: labelled("Budget", "Mid-range", "Splurge"),
        "regionlist": lambda: _region_list(template, value),
    }
    if name in LISTINGS:
        about = value("content") or value("description")
        return ": ".join(filter(None, (value("name"), about)))
    if name in renderers:
        return renderers[name]()
    if name in UNITS:
        return f"{value(1)} {UNITS[name]}" if value(1) else ""
    if name in CURRENCIES:
        return f"{value(1)} {name.upper()}" if value(1) else name.upper()
    if name in FIRST_VALUE or name.startswith("lang-"):
        return value(1)
    if name in BOXES:
        return f"\n{BOXES[name]}{value(1)}\n" if value(1) else ""
    if name not in IGNORED and not name.startswith("routebox-") and not _STATUS.match(name):
        unknown.add(name)
    return ""


def _measurement(template: Template, value: Callable[[int], str]) -> str:
    """{{convert|3|to|5|km|mi}} becomes "3 to 5 km": the original value, not the conversion."""
    words = [value(1)]
    position = 2
    while value(position).lower() in JOINERS and template.has(position + 1):
        words += [value(position), value(position + 1)]
        position += 2
    unit = value(position)
    return " ".join(filter(None, [*words, UNITS.get(unit.lower(), unit)]))


def _region_list(template: Template, value: Callable[[str], str]) -> str:
    lines, number = [], 1
    while template.has(f"region{number}name"):
        about = value(f"region{number}description")
        lines.append(": ".join(filter(None, (value(f"region{number}name"), about))))
        number += 1
    return "\n".join(filter(None, lines))
