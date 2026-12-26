# Phase 7: Final Testing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** started on 2026-12-25. The owner approved Phase 6 on the condition that its open faults were fixed, and asked for Phase 7 to start.

**Goal:** Score the finished agent and the baseline once on 80 questions that neither was tuned on, check a sample of guide claims, and publish the results, good or bad.

**Architecture:** The runner, the scoring and the comparison report from Phases 2 to 4 are reused. New are the questions, one command option, a sheet on which the owner marks claims, and the failure report.

**Tech Stack:** as in Phase 6. No new dependencies.

**Spec:** `docs/superpowers/specs/2026-12-15-travel-research-agent-design.md` (sections 8 and 9, row 7).

## Global Constraints

- 80 questions: 24 single-source, 28 multi-source, 12 current facts, 16 to decline or correct. With the 20 development questions this gives the design's 30, 35, 15 and 20.
- All 30 countries appear, and at least a third of the places are not featured ones.
- Every answer is checked in its source. Current facts are read on the official page, and that page's text is saved on the same day.
- **The owner reviews the questions before the first run.** No question changes after it, except a key that is proved wrong, and each such change is listed in the report.
- **Nothing is tuned on the 80 questions.** Faults found by them are reported, not fixed, before the scores are published.
- Runs pause at a limit and never change the model. Gemini: 500 requests a day, shared with Antara. Tavily: 1,000 searches a month.
- Targets: numbers that match the source 95%, claims supported by their citation 95%, correct refusals 90%, multi-source accuracy higher than the baseline.
- An AI judge scores claims only after it was compared with at least 30 claims marked by the owner.

## Expected use of the free limits

| | Agent, 80 questions | Baseline, 80 questions |
|---|---|---|
| Gemini requests | about 400 (5 each) | 80 |
| Tavily searches | up to 320 (4 each) | 80 |

So the two runs need at least two days, and at most 400 of the month's 1,000 searches.

## Review Focus

- A question whose right answer changed between the check and the run: the saved page decides, and the report says so.
- An answer key that refuses a right wording: each key is tested with one right and one wrong example, and every answer marked wrong is read by hand.
- A run stopped half-way by a limit: the same command continues it, with the same settings.
- A question that also stands in an older set: a test refuses repeated questions.
- The checker's second service giving other verdicts than the first: both are measured on the 40 known claims.

---

### Task 1: The checker on two services

**Files:** Modify `src/travel_agent/providers/llm.py`, `src/travel_agent/cli.py`, `web/src/screens/Ask.tsx`, `README.md`. Test `tests/providers/test_llm.py`, `tests/test_cli.py`, `web/src/screens.test.tsx`.

**Interfaces:** Produces `TwoHosts(first: LLMClient, second: LLMClient)` with `.model`, `.provider == "groq+cloudflare"` and `generate(...)`.

- [x] Tests: the second service answers when the first is at its limit or out; when both are, the first one's error is raised; other failures are not hidden; two different models are refused.
- [x] `TwoHosts` in `providers/llm.py`.
- [x] Measure Cloudflare on the 40 known claims. It is used only if it keeps no more wrong claims than Groq (2 of 16) and removes no more right ones (1 of 24). Measured: 1 of 16 kept, 1 of 24 removed.
- [x] Test, then `cli.checker(settings) -> LLMClient`: `TwoHosts` when both Cloudflare keys are set, else Groq alone. Used by `agent_parts` and `guide_clients`. `agent_code` names the service too, so a paused run cannot continue with another one.
- [x] The privacy line names Cloudflare in the command line, the site and the README.
- [x] Commit.

### Task 2: 80 questions

**Files:** Create `evals/final_questions.yaml`, `docs/reports/phase-7-questions.md` (for the owner to read), `tests/evals/test_final_questions.py`.

- [x] Tests: 80 questions, 24/28/12/16 by kind, IDs and questions not used in any older set, all 30 countries covered, every question that needs an answer has a source, a right and a wrong example, and the key accepts and refuses them.
- [x] Draft from the database (guides, facts, climate) and from official pages. Save the text of each official page in `D:/travel-agent-data/final-pages/`.
- [x] `check_gold` finds every expected passage.
- [x] **Stop: the owner reviews the questions.** Approved on 2026-12-25 ("Questions are right").

### Task 3: The final run

**Files:** Modify `src/travel_agent/cli.py`, `src/travel_agent/evals/compare.py`. Test `tests/test_cli.py`, `tests/evals/test_compare.py`.

- [x] Test, then `eval-agent --final`: only `evals/final_questions.yaml`; when the runs `agent-final` and `baseline-final` are complete it writes `docs/reports/phase-7-scores.md`, whose text says that nothing was tuned on these questions.
- [x] Show tries for each question beside speed, calls and tokens.
- [x] Run the agent, then the baseline, once each.

### Task 4: Are the claims supported?

**Files:** Create `src/travel_agent/evals/claims_sheet.py`, `docs/reports/phase-7-claims.md`. Test `tests/evals/test_claims_sheet.py`.

- [x] Test, then `tra sample-claims`: with a fixed seed, one claim from one guide of each of the 30 countries, and one claim from each of 30 final answers, each beside its cited source text, with an empty mark.
- [x] The owner marks at least 30 as supported or not. The AI judge marks the same ones without seeing the owner's marks, and the agreement is reported.
- [x] Only then the judge marks the rest. `tra judge-claims` uses two judges, because each claim had already passed one of the three checker models. Rule fixed before the run: each must agree on at least 27 of the 30, and a claim counts only if both support it. Result: 30 and 29 of 30, then 59 of 60 in all ([report](../../reports/phase-7-judge.md)).

### Task 5: Scores and failures

**Files:** Create `docs/reports/phase-7-failures.md`. Modify `README.md`, `Progress.md`, `Task.md`.

- [x] Read every answer that has a problem, and sort it: search, plan, writer, checker, source, or answer key.
- [x] Report every target beside its result, also the missed ones.
- [x] Fresh review of the phase (2026-12-26): no critical finding, three important ones about wording, corrected.
- [x] The owner's approval (2026-12-26).
