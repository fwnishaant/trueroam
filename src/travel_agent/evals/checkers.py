"""Compares checker models on claims whose right label is known."""

import time
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel

from travel_agent.agent.budget import Budget, Caller, Limits
from travel_agent.agent.check import check_claims
from travel_agent.agent.write import Claim
from travel_agent.providers.llm import LLMClient
from travel_agent.retrieval.lookup import Evidence

PER_REQUEST = 5  # claims checked together, as the agent does for one answer
Label = Literal["supported", "disputed", "unverified"]


class ClaimCase(BaseModel):
    id: str
    question: str
    claim: str
    evidence: list[Evidence]
    cited: list[int]  # counts from 1 in `evidence`
    label: Label
    source: str = ""  # the question and run the claim came from
    note: str = ""


def load_cases(path: Path) -> list[ClaimCase]:
    return [ClaimCase(**item) for item in yaml.safe_load(path.read_text(encoding="utf-8"))]


def run_checker(cases: list[ClaimCase], client: LLMClient) -> dict:
    """Each group of claims goes in one request, with its evidence numbered as one answer."""
    budget = Budget(Limits(ai_calls=10_000, tokens=10**9, seconds=10**9))
    caller, start = Caller(client, None, budget), time.monotonic()
    labels, reasons = [], []
    for first in range(0, len(cases), PER_REQUEST):
        group = cases[first : first + PER_REQUEST]
        evidence, claims = {}, []
        for c in group:
            offset = len(evidence)
            evidence |= {offset + n: e for n, e in enumerate(c.evidence, 1)}
            ids = [offset + i for i in c.cited]
            claims.append(Claim(text=c.claim, evidence_ids=ids, topic="other"))
        kept, removed = check_claims(" / ".join(dict.fromkeys(c.question for c in group)), claims,
                               evidence, caller)  # fmt: skip
        found = {(k.text, tuple(k.evidence_ids)): k.label for k in kept}
        labels += [found.get((c.text, tuple(c.evidence_ids)), "unverified") for c in claims]
        refused = {(r.claim.text, tuple(r.claim.evidence_ids)): r.reason for r in removed}
        reasons += [refused.get((c.text, tuple(c.evidence_ids)), "") for c in claims]
    seconds = round(time.monotonic() - start, 1)
    return {"labels": labels, "reasons": reasons, "requests": budget.ai_calls,
            "tokens": budget.tokens, "seconds": seconds}  # fmt: skip


def checker_report(results: dict[str, dict], cases: list[ClaimCase]) -> str:
    wrong = [c for c in cases if c.label == "unverified"]
    right = [c for c in cases if c.label != "unverified"]
    disputed = [c for c in cases if c.label == "disputed"]
    lines = [
        "# Phase 4: checker models on 40 known claims",
        "",
        "Each model labels the same claims, 5 to a request. A wrong claim kept is the worse "
        "mistake: the user would see it.",
        "",
        "| Model | Wrong claims kept | Right claims removed | Disagreements found | Requests "
        "| Tokens | Seconds |",
        "|---|---|---|---|---|---|---|",
    ]
    mistakes = []
    for model, result in results.items():
        got = dict(zip((c.id for c in cases), result["labels"], strict=True))
        kept = [c for c in wrong if got[c.id] != "unverified"]
        removed = [c for c in right if got[c.id] == "unverified"]
        found = [c for c in disputed if got[c.id] == "disputed"]
        lines.append(
            f"| {model} | {len(kept)} of {len(wrong)} | {len(removed)} of {len(right)} "
            f"| {len(found)} of {len(disputed)} | {result['requests']} | {result['tokens']} "
            f"| {result['seconds']} |"
        )
        mistakes += [f"- {model}, {c.id}: expected {c.label}, got {got[c.id]}. {c.claim}"
                     for c in cases if got[c.id] != c.label]  # fmt: skip
    return "\n".join([*lines, "", "## Every label that differs from the key", "", *mistakes, ""])
