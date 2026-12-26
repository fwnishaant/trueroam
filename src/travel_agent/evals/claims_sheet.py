"""Random claims beside their source text, for a person to mark as supported or not."""

import random
import re
from datetime import date

from pydantic import BaseModel

from travel_agent.evals.baseline_eval import RunRow
from travel_agent.evals.checkers import ClaimCase
from travel_agent.guides.write import WrittenGuide
from travel_agent.retrieval.lookup import Evidence

# Claims end with a full stop or a date note. Marks inside a date note are not the end of one.
_CLAIM = re.compile(r"(\S.*?[.!?)])((?: \[\d+\])+)(?= |$)", re.DOTALL)
_SHOWN = 1500  # characters of a source that are shown: a whole year of weather fits


class SampledClaim(BaseModel):
    id: str
    about: str  # the guide's place, or the question
    claim: str
    evidence: list[Evidence]


def answer_claims(text: str) -> list[tuple[str, list[int]]]:
    return [(claim, [int(n) for n in re.findall(r"\d+", marks)])
            for claim, marks in _CLAIM.findall(text)]  # fmt: skip


def from_guides(guides: list[WrittenGuide], seed: int) -> list[SampledClaim]:
    """One claim from one guide of each country."""
    pick, found = random.Random(seed), []
    full = [g for g in sorted(guides, key=lambda g: g.place) if any(s.claims for s in g.sections)]
    for country in sorted({g.country for g in full}):
        guide = pick.choice([g for g in full if g.country == country])
        claim = pick.choice([c for s in guide.sections for c in s.claims])
        found.append(
            SampledClaim(
                id=f"guide-{guide.place}",
                about=f"{guide.place}, {country}",
                claim=claim.text,
                evidence=[guide.evidence[i] for i in claim.evidence_ids],
            )
        )
    return found


def from_answers(rows: list[RunRow], count: int, seed: int) -> list[SampledClaim]:
    """One claim from each of `count` answers."""
    pick = random.Random(seed)
    usable = [(r, claims) for r in rows
              if r.answer and (claims := answer_claims(r.answer.reply.answer))]  # fmt: skip
    chosen = pick.sample(usable, min(count, len(usable)))
    found = []
    for row, claims in sorted(chosen, key=lambda item: item[0].id):
        text, ids = pick.choice(claims)
        pages = [row.answer.evidence[i - 1] for i in ids]
        found.append(SampledClaim(id=row.id, about=row.answer.question, claim=text, evidence=pages))
    return found


def excerpt(claim: str, text: str) -> str:
    """The part of a long page that shares the most words and numbers with the claim."""
    text = " ".join(text.split())
    if len(text) <= _SHOWN:
        return text
    words = {w for w in re.findall(r"\w+", claim.lower()) if len(w) > 3 or w.isdigit()}

    def shared(start: int) -> int:
        return len(words & set(re.findall(r"\w+", text[start : start + _SHOWN].lower())))

    best = max(range(0, len(text) - _SHOWN // 2, 100), key=shared)
    return f"… {text[best : best + _SHOWN]} …"


def claims_sheet(claims: list[SampledClaim], made_on: date) -> str:
    lines = [
        "# Phase 7: are the claims supported by their sources?",
        "",
        f"{len(claims)} claims chosen at random on {made_on}: from the written guides and from "
        "the answers of the final test.",
        "",
        "**What to do:** for at least 30, read the claim and the source text below it. Write "
        "**yes** if the text says what the claim says, with the same numbers and the same place. "
        "Write **no** if something is different or missing. Long pages are cut (…): open the link "
        "when you are unsure. Judge only against the source, not against what is true today.",
        "",
        "Guide texts: Wikivoyage, CC BY-SA 4.0. Weather: Open-Meteo, CC BY 4.0. Country facts: "
        "Wikidata, CC0. Short excerpts of other websites belong to their owners.",
    ]
    for number, item in enumerate(claims, 1):
        lines += ["", f"## {number}. {item.about}", "", f"**Claim:** {item.claim}", ""]
        for page in item.evidence:
            name = f"[{page.title}]({page.source_url})" if page.source_url else page.title
            lines += [f"> {name}: {excerpt(item.claim, page.text)}", ">"]
        lines += ["", "**Your mark (yes or no):** "]
    return "\n".join(lines) + "\n"


def owner_marks(sheet: str) -> list[bool | None]:
    """One mark for each claim: yes, no, or None while it is empty."""
    known = {"yes": True, "no": False, "": None}
    marks = re.findall(r"^\*\*Your mark \(yes or no\):\*\*(.*)$", sheet, re.MULTILINE)
    for number, mark in enumerate(marks, 1):
        if mark.strip().lower() not in known:
            raise ValueError(f"Claim {number} has the mark '{mark.strip()}'. Write yes or no.")
    return [known[mark.strip().lower()] for mark in marks]


def judge_cases(claims: list[SampledClaim]) -> list[ClaimCase]:
    """What a judge gets. `label` is required by the type but is never sent."""
    return [
        ClaimCase(
            id=c.id,
            question=c.about,
            claim=c.claim,
            # The numbers in `inputs` belong to the old answer. All the evidence is cited here.
            evidence=[e.model_copy(update={"inputs": []}) for e in c.evidence],
            cited=list(range(1, len(c.evidence) + 1)),
            label="unverified",
        )
        for c in claims
    ]


def judge_report(
    claims: list[SampledClaim], marks: list[bool | None], results: dict[str, dict], made_on: date
) -> str:
    """`results` holds each judge's labels and reasons, in the order of the claims."""
    # A disputed claim is stated by its source too: only another source says something else.
    said = {name: [x != "unverified" for x in r["labels"]] for name, r in results.items()}
    both = [all(votes) for votes in zip(*said.values(), strict=True)]
    marked = [n for n, mark in enumerate(marks) if mark is not None]
    rest = [n for n, mark in enumerate(marks) if mark is None]
    lines = [
        "# Phase 7: the AI judges",
        "",
        f"Made by code on {made_on}. The owner marked {len(marked)} of the {len(claims)} claims in "
        "[the claim sheet](phase-7-claims.md) and found "
        f"{sum(marks[n] is True for n in marked)} supported. The judges did not see these marks.",
        "",
        "| Judge | Agrees with the owner | Finds supported, of the rest |",
        "|---|---|---|",
    ]
    for name, votes in said.items():
        agreed = sum(votes[n] == marks[n] for n in marked)
        kept = sum(votes[n] for n in rest)
        lines.append(f"| {name} | {agreed} of {len(marked)} | {kept} of {len(rest)} |")
    lines += ["", "| Claims from | Supported, by every judge |", "|---|---|"]
    guides = [n for n, c in enumerate(claims) if c.id.startswith("guide-")]
    answers = [n for n in range(len(claims)) if n not in guides]
    for title, group in (("Written guides", guides), ("Answers of the final test", answers)):
        lines.append(f"| {title} | {sum(both[n] for n in group)} of {len(group)} |")
    lines += ["", "## Every claim a judge refused", ""]
    refused = [
        f"- Claim {n + 1}, {name}: {results[name]['reasons'][n]} *{claims[n].claim}*"
        for n in range(len(claims))
        for name in results
        if not said[name][n]
    ]
    return "\n".join([*lines, *(refused or ["None."])]) + "\n"
