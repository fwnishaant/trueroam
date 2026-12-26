"""The recorded demo: real answers, saved with their date, for a site that runs nothing live."""

import json
import re
import shutil
from collections.abc import Callable
from datetime import date
from pathlib import Path

from pydantic import BaseModel

from travel_agent.agent.graph import AgentAnswer
from travel_agent.guides.write import WrittenGuide

# A path of this computer, in any of the ways that Windows and Git Bash write it, or a private
# address: git may know only the public one.
_PRIVATE = re.compile(
    r"(?<![a-z])[cd]:[\\/](?!/)|/d/(projects|travel-agent-data)|@gmail\.com", re.IGNORECASE
)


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


def export(
    recorded: list[Recorded],
    guides: list[WrittenGuide],
    reports: Path,
    names: list[str],
    out: Path,
    secrets: list[str],
) -> None:
    """Write the site's files. If a secret is in one of them, nothing is written."""
    guides = sorted(guides, key=lambda guide: guide.place)
    answers = [row.model_dump(mode="json") for row in recorded]
    files = {
        "answers.json": answers,
        # Numbers, because accents, slashes and capitals in a file name can break an address.
        "places.json": [
            {"title": g.place, "country": g.country, "file": n} for n, g in enumerate(guides)
        ],
        "results.json": {
            "reports": [
                {"name": name, "markdown": (reports / name).read_text(encoding="utf-8")}
                for name in names
            ]
        },
    }
    for n, guide in enumerate(guides):
        files[f"guides/{n}.json"] = guide.model_dump(mode="json")
    pages = [files[f"guides/{n}.json"] for n in range(len(guides))]
    for shown in [*(row["answer"] for row in answers), *pages]:
        for item in shown["evidence"].values():
            item["text"] = ""  # the pages show title, link and date; other sites' text stays out
    texts = {
        name: json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        for name, data in files.items()
    }
    for name, text in texts.items():
        plain = text.replace("\\\\", "\\")  # JSON doubles each backslash
        if _PRIVATE.search(plain) or any(secret in plain for secret in secrets):
            raise ValueError(f"{name} holds a key, a private address or a path of this computer.")
    if out.exists():
        shutil.rmtree(out)
    for name, text in texts.items():
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        (out / name).write_text(text, encoding="utf-8", newline="\n")
