"""Turns a Wikivoyage guide into clean sections and structured listings."""

import html
import re
from collections import Counter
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
from travel_agent.ingest.geography import clean_title
from travel_agent.models import Listing, ParsedGuide, Section

LISTINGS = {"see", "do", "buy", "eat", "drink", "sleep", "go", "learn", "event", "listing"}
# Listing fields saved as text: their name in the guides, then ours.
TEXT_FIELDS = {
    "alt": "other_name", "address": "address", "directions": "directions", "hours": "hours",
    "price": "price", "checkin": "check_in", "checkout": "check_out", "url": "url",
    "phone": "phone", "tollfree": "toll_free", "email": "email", "wikidata": "wikidata_id",
}  # fmt: skip
SAVED_FIELDS = {*TEXT_FIELDS, "name", "content", "description", "lat", "long", "lastedit"}
UNITS = {
    "km": "km", "m": "m", "meter": "m", "metre": "m", "mm": "mm", "mi": "mi", "ft": "ft",
    "feet": "ft", "c": "°C", "f": "°F", "km2": "km²", "m2": "m²", "sqm": "m²", "ft2": "sq ft",
    "sqft": "sq ft", "sqmi": "sq mi", "squaremile": "sq mi", "acre": "acres", "ha": "ha",
    "kg": "kg", "km/h": "km/h", "mph": "mph",
    "mile": "mi", "kilometer": "km", "foot": "ft", "in": "in", "inch": "in", "yard": "yd",
    "yards": "yd", "yd": "yd", "mi2": "sq mi", "squarefeet": "sq ft", "squarefoot": "sq ft",
    "hectare": "ha", "lb": "lb", "oz": "oz", "ounce": "oz", "g": "g", "ml": "ml",
    "celsius": "°C", "fahrenheit": "°F", "kmh": "km/h", "milesperhour": "mph",
}  # fmt: skip
CURRENCIES = {
    "jpy", "inr", "thb", "usd", "eur", "gbp", "aud", "cad", "cny", "hkd", "krw", "sgd",
    "myr", "idr", "vnd", "lkr", "npr", "chf", "nzd", "rub", "twd", "aed", "bdt",
    "egp", "try", "zar", "mxn", "brl", "mvr", "huf", "php", "dkk", "nok", "sek", "isk", "czk",
    "pln", "gel", "clp", "ars", "pen", "cop", "sar", "kwd", "qar", "omr", "bhd", "ils", "jod",
    "mad", "dzd", "tnd", "uah", "all", "kes", "tzs", "khr", "lak", "mmk", "pkr", "ntd",
}  # fmt: skip
# Templates whose first value is the visible text.
FIRST_VALUE = {"station", "phone", "iata", "email", "nowrap", "center", "ili", "ipa", "quote"}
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
DROPPED_TAGS = {"ref", "gallery", "references", "math", "timeline", "templatestyles"}
DROPPED_LINKS = ("file:", "image:", "category:")
JOINERS = {"to", "by", "and", "or", "x", "-", "–", "+"}

_STATUS = re.compile(r"^(outline|usable|guide|star|stub|informative)\s*([a-z ]+)$")
_PLACE_KINDS = {"country", "region", "city", "district", "park", "airport"}


def parse_guide(page: RawPage) -> ParsedGuide:
    # The parser would read a wide space as part of a web address.
    # Bold and italics are left as quote marks: parsed as tags, one odd mix ('''''a'' b''')
    # swallowed every later heading. _render removes the marks.
    code = mwparserfromhell.parse(page.wikitext.replace("\u3000", " "), skip_style_tags=True)
    guide = ParsedGuide(
        page_id=page.page_id,
        title=page.title,
        revision_id=page.revision_id,
        revised_at=page.revised_at,
    )
    unknown: set[str] = set()
    unsaved: Counter[str] = Counter()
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
                unsaved.update(_unsaved_fields(template))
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
    guide.unsaved_fields = dict(unsaved)
    return guide


def _name(template: Template) -> str:
    raw = re.sub(r"<!--.*?-->", "", str(template.name), flags=re.S)
    return " ".join(raw.replace("_", " ").split()).lower()


def _read_place_details(code: Wikicode, guide: ParsedGuide) -> None:
    for template in code.filter_templates(recursive=False):
        name = _name(template)
        if name == "ispartof" and template.has(1):
            parent = clean_title(str(template.get(1).value))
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
        lat=lat,
        lon=lon,
        last_edited=_edit_date(value("lastedit"), guide_date),
        **{ours: value(theirs) for theirs, ours in TEXT_FIELDS.items()},
    )


def _unsaved_fields(template: Template) -> list[str]:
    names = [(str(p.name).strip(), p.value) for p in template.params]
    return [n for n, value in names if n not in SAVED_FIELDS and _render(value, set())]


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
    if name == "table":
        return _table(tag, unknown)
    if name == "br":
        return "\n"
    if name == "li" and tag.wiki_markup:
        return "- "
    return _raw(tag.contents, unknown)


def _table(table: Tag, unknown: set[str]) -> str:
    """One line per row. Empty cells keep their place, so values stay under their headings."""
    lines: list[str] = []
    rows: list[list[Tag]] = [[]]  # cells before the first row marker belong to the first row
    for node in table.contents.filter_tags(recursive=False):
        if str(node).startswith("|+"):
            lines.append(_render(node.contents, unknown).lstrip("+ "))
        elif _is_cell(node):
            rows[0].append(node)
        elif str(node.tag).strip().lower() == "tr":
            rows.append([c for c in node.contents.filter_tags(recursive=False) if _is_cell(c)])

    merged: dict[int, tuple[int, str]] = {}  # column: how many more rows its cell covers, text
    for row in filter(None, rows):
        values: list[str] = []
        for cell in [*row, None]:
            while len(values) in merged:
                left, text = merged.pop(len(values))
                if left > 1:
                    merged[len(values)] = (left - 1, text)
                values.append(text)
            if cell is None:
                break
            text, height = _render(cell.contents, unknown), _span(cell, "rowspan")
            for part in [text] + [""] * (_span(cell, "colspan") - 1):
                if height > 1:
                    merged[len(values)] = (height - 1, part)
                values.append(part)
        if any(v.startswith("- ") or "\n- " in v or v.count("\n") > 2 for v in values):
            lines.append("\n".join(filter(None, values)))  # a table used for layout, not data
        else:
            lines.append(" | ".join(v.replace("\n", "; ") for v in values).rstrip(" |"))
    return "\n" + "\n".join(filter(None, lines)) + "\n"


def _is_cell(tag: Tag) -> bool:
    return str(tag.tag).strip().lower() in ("td", "th")


def _span(cell: Tag, name: str) -> int:
    text = str(cell.get(name).value).strip() if cell.has(name) else ""
    return int(text) if text.isdigit() else 1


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
        "frac": lambda: _fraction(value(1), value(2), value(3)),
        "time": lambda: "–".join(filter(None, (value(1), value(2)))),
        "€": lambda: f"€{value(1)}",
        "us$": lambda: f"US${value(1)}",
        "snd": lambda: " – ",
        "emdash": lambda: "—",
        "okina": lambda: "ʻ",
        "w": lambda: value(2) or value(1),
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
        return _measurement(template, value, UNITS[name]) if value(1) else ""
    if name in CURRENCIES:
        return f"{value(1)} {name.upper()}" if value(1) else name.upper()
    if name in FIRST_VALUE or name.startswith("lang-"):
        return value(1)
    if name in BOXES:
        return f"\n{BOXES[name]}{value(1)}\n" if value(1) else ""
    if name not in IGNORED and not name.startswith("routebox-") and not _STATUS.match(name):
        unknown.add(name)
    return ""


def _fraction(a: str, b: str, c: str) -> str:
    """{{frac|1|2}} is 1/2 and {{frac|2|1|3}} is 2 1/3."""
    return f"{a} {b}/{c}" if c else "/".join(filter(None, (a, b)))


def _measurement(template: Template, value: Callable[[int], str], unit: str = "") -> str:
    """{{convert|3|to|5|km|mi}} becomes "3 to 5 km": the original value, not the conversion."""
    words = [value(1)]
    position = 2
    while value(position).lower() in JOINERS and template.has(position + 1):
        words += [value(position), value(position + 1)]
        position += 2
    unit = unit or value(position)
    return " ".join(filter(None, [*words, UNITS.get(unit.lower(), unit)]))


def _region_list(template: Template, value: Callable[[str], str]) -> str:
    found = (re.fullmatch(r"region(\d+)name", str(p.name).strip()) for p in template.params)
    lines = []
    for number in sorted({int(match[1]) for match in found if match}):
        about, items = value(f"region{number}description"), value(f"region{number}items")
        line = ": ".join(filter(None, (value(f"region{number}name"), about)))
        lines.append(f"{line} ({items})" if items else line)
    return "\n".join(filter(None, lines))
