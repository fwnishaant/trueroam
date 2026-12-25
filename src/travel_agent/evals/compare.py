"""Compares saved runs of the agent and the baseline, measured in the same way."""

from datetime import date
from statistics import median

from travel_agent.agent.sources import site_kind
from travel_agent.baseline import BaselineAnswer
from travel_agent.evals.baseline_eval import KINDS, RunRow, cited_numbers, problems, score
from travel_agent.evals.questions import Question

Sites = dict[str, dict[str, list[str]]]


def official_cited(answer: BaselineAnswer, sites: Sites) -> bool:
    """Judged only by the address, so that both systems are treated alike."""
    official = {site for topics in sites.values() for found in topics.values() for site in found}
    count = len(answer.evidence)
    cited = [answer.evidence[n - 1] for n in cited_numbers(answer) if 1 <= n <= count]
    cited += [answer.evidence[n - 1] for e in cited for n in e.inputs]
    return any(
        e.kind == "web" and site_kind(e.source_url, official, set()) == "official" for e in cited
    )


def blank_decline(answer: BaselineAnswer) -> bool:
    return answer.reply.declined and not answer.reply.answer.strip()


def comparison_report(
    dev: list[Question],
    hard: list[Question],
    runs: dict[str, list[RunRow]],
    sites: Sites,
    made_on: date,
    test: bool = False,  # the hard set is then the new test questions
    final: bool = False,  # dev is then the 80 final questions
) -> str:
    questions = [*dev, *hard]
    by_run = {name: {r.id: r for r in rows} for name, rows in runs.items()}
    for name, rows in by_run.items():
        if missing := [q.id for q in questions if q.id not in rows]:
            raise ValueError(f"{name} has no answer for: {', '.join(missing)}")

    def line(measure: str, value) -> str:
        return f"| {measure} | {' | '.join(str(value(rows)) for rows in by_run.values())} |"

    def scored(asked, rows):
        return [(q, rows[q.id].answer, score(q, rows[q.id].answer)) for q in asked
                if rows[q.id].answer]  # fmt: skip

    def complete(asked):
        def value(rows):
            right = sum(s.facts_found == s.facts_total for _, _, s in scored(asked, rows))
            return f"{right} of {len(asked)}"

        return value

    def each(measure):
        """For every answer of a run that gave one."""
        return lambda rows: [measure(r.answer) for r in rows.values() if r.answer]

    def average(measure, style):
        return lambda rows: format(sum(v := each(measure)(rows)) / max(len(v), 1), style)

    def numbers(rows):
        scores = [s for _, _, s in scored(questions, rows)]
        total = sum(s.numbers_total for s in scores)
        return f"{total - sum(len(s.numbers_not_in_citations) for s in scores)} of {total}"

    groups = {name: [q for q in dev if q.kind == kind] for kind, name in KINDS.items()}
    declines = groups.pop(KINDS["decline"])
    held_out = "New test questions" if test else "Hard questions"
    groups[held_out] = hard
    current = groups[KINDS["current"]]
    facts = [q for asked in groups.values() for q in asked]
    title = "# Phase 3: agent and baseline scores"
    tuned = (
        f"The development questions were used to tune the agent. The {held_out.lower()} were not."
    )
    if test:
        title = "# Phase 3b: agent and baseline scores on the new test questions"
    if final:
        title = "# Phase 7: agent and baseline scores on the 80 final questions"
        tuned = "Nothing was tuned on these questions."
    lines = [
        title,
        "",
        f"Created {made_on} by `tra eval-agent`. Every run is shown.",
        "",
        f"| Measure | {' | '.join(runs)} |",
        f"|---|{'---|' * len(runs)}",
        *(line(f"{name}: all expected facts", complete(a)) for name, a in groups.items() if a),
        line("All of these together", complete(facts)),
        *[
            line(
                "Right to decline or correct",
                lambda rows: f"{sum(s.decline_correct for _, _, s in scored(declines, rows))}"
                f" of {len(declines)}",
            )
        ][: bool(declines)],
        line("Declined with no reason given", lambda rows: sum(each(blank_decline)(rows))),
        line(
            "Declined without need",
            lambda rows: sum(not s.decline_correct for _, _, s in scored(facts, rows)),
        ),
        *[
            line(
                "Current facts that cite an official site",
                lambda rows: f"{sum(official_cited(a, sites) for _, a, _ in scored(current, rows))}"
                f" of {len(current)}",
            )
        ][: bool(current)],
        line("Numbers in the cited evidence", numbers),
        line(
            "Answers with no citation",
            lambda rows: sum(
                each(lambda a: not a.reply.declined and not cited_numbers(a))(rows)
            ),
        ),
        line("No usable answer", lambda rows: sum(r.answer is None for r in rows.values())),
        line(
            "Middle time in seconds",
            lambda rows: f"{median(each(lambda a: a.latency_ms)(rows) or [0]) / 1000:.1f}",
        ),
        line("AI calls for each question", average(lambda a: (a.trace or ONE)["ai_calls"], ".1f")),
        line("Tokens for each question", average(lambda a: a.tokens, ",.0f")),
        line(
            "Web searches for each question",
            average(lambda a: (a.trace or ONE)["web_searches"], ".1f"),
        ),
        line(
            "Tries for each question",
            lambda rows: f"{sum(r.tries for r in rows.values()) / max(len(rows), 1):.1f}",
        ),
        line(
            "Stopped early by a limit",
            lambda rows: sum(each(lambda a: bool((a.trace or ONE)["stopped_early"]))(rows)),
        ),
        "",
        "**What this does not show.** Code checks whether expected facts and numbers are present, "
        "not whether each claim is supported. A number that the baseline worked out counts as not "
        "in the evidence. The agent's calculations count as evidence, because code made them. "
        f"{tuned} "
        f"{len(questions)} questions are a small sample.",
        "",
        "## Answers with a problem",
    ]  # fmt: skip
    for question in questions:
        found = {n: f for n, rows in by_run.items() if (f := problems(question, rows[question.id]))}
        if found:
            lines += ["", f"### {question.id}", "", f"**Question:** {question.question}", ""]
        for name, items in found.items():
            lines.append(f"- {name}: {' '.join(items)}")
            if answer := by_run[name][question.id].answer:
                lines.append(f"  - Answer: {' '.join(answer.reply.answer.split()) or '(blank)'}")
    return "\n".join(lines) + "\n"


# The baseline always makes one AI call and one web search, and keeps no trace.
ONE = {"ai_calls": 1, "web_searches": 1, "stopped_early": ""}
