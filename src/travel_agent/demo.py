"""The recorded demo: real answers, saved with their date, for a site that runs nothing live."""

from collections.abc import Callable
from datetime import date
from pathlib import Path

from pydantic import BaseModel

from travel_agent.agent.graph import AgentAnswer


class Recorded(BaseModel):
    question: str
    recorded_on: date
    steps: list[str]
    answer: AgentAnswer


def record(
    questions: list[str],
    answer: Callable[[str, Callable[[str], None]], AgentAnswer],  # question, progress
    path: Path,
    today: date,
) -> list[Recorded]:
    """Ask what is not in the file yet. Each answer is saved at once, so a limit loses nothing."""
    saved = {}
    if path.exists():
        rows = map(Recorded.model_validate_json, path.read_text(encoding="utf-8").splitlines())
        saved = {row.question: row for row in rows}
    for question in questions:
        if question in saved:
            continue
        steps: list[str] = []
        made = answer(question, steps.append)
        row = Recorded(question=question, recorded_on=today, steps=steps, answer=made)
        with path.open("a", encoding="utf-8", newline="\n") as file:
            file.write(row.model_dump_json() + "\n")
        saved[question] = row
    return [saved[question] for question in questions]
