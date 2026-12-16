"""Test questions with answers checked against their sources."""

from collections import Counter
from datetime import date
from pathlib import Path
from typing import Literal, Self

import yaml
from pydantic import BaseModel, field_validator, model_validator

from travel_agent.retrieval.passages import Passage, build_passages
from travel_agent.store import Store


class Gold(BaseModel):
    """A passage that search should find."""

    place: str
    section: str
    listing: str | None = None
    contains: str  # long sections are split, so this picks the part with the answer

    def matches(self, passage: Passage) -> bool:
        return (
            (self.place, self.section, self.listing)
            == (passage.place, passage.section, passage.listing)
        ) and self.contains in passage.text

    def __str__(self) -> str:
        return " > ".join(filter(None, [self.place, self.section, self.listing]))


class Fact(BaseModel):
    fact: str  # shown in reports
    accept: list[str]  # wordings, or patterns that start with "re:"


class Question(BaseModel):
    id: str
    kind: Literal["single", "multi", "current", "decline"]
    question: str
    # Every fact the answer needs. For "decline", wordings that correct the question's mistake.
    must_include: list[Fact] = []
    right_example: str = ""  # invented answers that test the answer key itself
    wrong_examples: list[str] = []
    gold: list[Gold] = []
    source_urls: list[str] = []
    checked_on: date
    note: str = ""

    @field_validator("must_include", mode="before")
    @classmethod
    def plain_lists(cls, value: list) -> list:
        return [{"fact": v[0], "accept": v} if isinstance(v, list) else v for v in value]

    @model_validator(mode="after")
    def has_an_answer(self) -> Self:
        if self.kind != "decline" and not self.must_include:
            raise ValueError("must_include is empty")
        return self


def load_questions(path: Path) -> list[Question]:
    questions = [Question(**row) for row in yaml.safe_load(path.read_text(encoding="utf-8"))]
    repeated = [i for i, n in Counter(q.id for q in questions).items() if n > 1]
    if repeated:
        raise ValueError(f"Repeated question IDs: {', '.join(repeated)}")
    return questions


def check_gold(questions: list[Question], store: Store) -> list[str]:
    """Expected passages that are not in the database."""
    problems = []
    for question in questions:
        for gold in question.gold:
            guide = store.get_place(gold.place)
            if guide is None or not any(gold.matches(p) for p in build_passages(guide)):
                problems.append(f"{question.id}: {gold} does not contain {gold.contains!r}")
    return problems
