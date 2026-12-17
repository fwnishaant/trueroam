"""Scores how often search finds the passages that hold the answer."""

import time
from datetime import date

from pydantic import BaseModel

from travel_agent.agent.sources import MIN_SCORE
from travel_agent.evals.questions import Question
from travel_agent.retrieval.index import GuideIndex, Mode

NAMES = {
    "keyword": "Keywords only",
    "meaning": "Meaning only",
    "hybrid": "Both joined",
    "reranked": "Both joined, then re-ranked",
}


class SearchScore(BaseModel):
    mode: Mode
    found: int
    total: int
    mean_reciprocal_rank: float  # 1.0 means every expected passage came first
    ms_per_question: float
    missed: list[str]
    lowest_score: float  # of the expected passages that were found


def score_search(
    index: GuideIndex, questions: list[Question], mode: Mode, limit: int = 8
) -> SearchScore:
    asked = [q for q in questions if q.gold]
    ranks, missed, found_scores, seconds = [], [], [], 0.0
    for question in asked:
        started = time.perf_counter()
        hits = index.search(question.question, mode=mode, limit=limit)
        seconds += time.perf_counter() - started
        for gold in question.gold:
            rank = next((n for n, h in enumerate(hits, 1) if gold.matches(h.passage)), None)
            ranks.append(1 / rank if rank else 0.0)
            if rank is None:
                missed.append(f"{question.id}: {gold}")
            else:
                found_scores.append(hits[rank - 1].score)
    return SearchScore(
        mode=mode,
        found=sum(r > 0 for r in ranks),
        total=len(ranks),
        mean_reciprocal_rank=sum(ranks) / len(ranks),
        ms_per_question=seconds * 1000 / len(asked),
        missed=missed,
        lowest_score=min(found_scores, default=0.0),
    )


def search_report(scores: list[SearchScore], asked: int, passages: int, made_on: date) -> str:
    lines = [
        "# Phase 2: search scores",
        "",
        f"Created {made_on}. {asked} of the 20 development questions need a guide passage, "
        f"{scores[0].total} passages in total. Each search looks through {passages:,} passages and "
        "returns 8.",
        "",
        "| Search | Expected passages found | Mean reciprocal rank | Time per question |",
        "|---|---|---|---|",
    ]
    for s in scores:
        lines.append(
            f"| {NAMES[s.mode]} | {s.found} of {s.total} | {s.mean_reciprocal_rank:.2f} | "
            f"{s.ms_per_question:.0f} ms |"
        )
    lines += [
        "",
        "Mean reciprocal rank is 1.00 when every expected passage comes first. Questions that "
        "need two passages cannot reach it.",
        "",
        f"The lowest re-rank score of an expected passage is {scores[-1].lowest_score:.3f}. The "
        f"agent leaves out passages below {MIN_SCORE}, the highest cut-off that keeps them all.",
        "",
        "This is a small set written to choose settings, so it does not prove overall accuracy.",
        "",
        "## Passages not found",
        "",
    ]
    for s in scores:
        lines.append(f"- **{NAMES[s.mode]}:** {'; '.join(s.missed) or 'none'}")
    return "\n".join(lines) + "\n"
