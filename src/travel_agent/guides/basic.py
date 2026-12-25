"""The page of a country with basic coverage: its own guide text and key facts. No AI."""

import re
from datetime import date
from typing import Literal

from pydantic import BaseModel

from travel_agent.agent.write import ENTRY_WORDS
from travel_agent.guides.material import Part, about_border, gather
from travel_agent.guides.write import current
from travel_agent.retrieval.lookup import Evidence
from travel_agent.retrieval.passages import build_passages
from travel_agent.store import Store

# No AI reads these pages, so border rules without the word "visa" are found by their wording.
_BORDER_LINE = re.compile(
    r"\b(citizens|nationals|passport holders|holders of)\b[^.\n]*"
    r"\b(stay|enter|visit|days|months)\b|"
    r"\b(stay|enter|remain)\b[^.\n]*\b(citizens|nationals|passport holders)\b|"
    r"\bvaccinat\w*[^.\n]*\b(to enter|entering|entry|on arrival|arriving)\b|"
    r"\b(to enter|entering|entry|on arrival|arriving)\b[^.\n]*\bvaccinat|"
    r"\btourist cards?\b|"
    r"\b(must|need|require\w*|proof|show|have)\b[^.\n]*"
    r"\b(return|onward)( or onward| or return)? tickets?\b",
    re.IGNORECASE,
)


class BasicGuide(BaseModel):
    basic: Literal[True] = True
    place: str
    parts: dict[Part, list[int]]  # numbers of the evidence shown in each part
    entry_left_out: int  # paragraphs on entry rules: they may be old, so they are never shown
    evidence: dict[int, Evidence]


def basic_guide(title: str, store: Store, today: date) -> BasicGuide:
    evidence, parts = {}, {}
    for part, items in gather(title, store).parts.items():
        if part == "checklist":  # only the writer makes one
            continue
        parts[part] = []
        for item in current([_without_entry(item) for item in items], today):
            evidence[len(evidence) + 1] = item
            parts[part].append(len(evidence))
    left_out = 0
    for passage in build_passages(store.get_place(title)):
        lines = passage.text.split("\n")
        left_out += about_border(passage) or sum(map(is_border_line, lines))
    return BasicGuide(place=title, parts=parts, entry_left_out=left_out, evidence=evidence)


def is_border_line(line: str) -> bool:
    return bool(ENTRY_WORDS.search(line) or _BORDER_LINE.search(line))


def _without_entry(item: Evidence) -> Evidence:
    lines = [line for line in item.text.split("\n") if not is_border_line(line)]
    return item.model_copy(update={"text": "\n".join(lines)})
