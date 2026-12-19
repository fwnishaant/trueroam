# Phase 3b: Improve the agent before Phase 4

**Goal:** fix the causes found in Phase 3, then test once on 8 questions the agent has never seen.

**Tune on:** the 20 development questions and the 8 old hard questions (their answers were read, so
they are no longer unseen). **Test on:** the 8 new questions in `evals/test_questions.yaml`, two
runs for the agent and two for the baseline, only after all changes are done. Nothing is changed
after the test answers are read.

Rules from Phase 3 stay: tests use no network or AI; scored runs pause at a limit and never switch
models; each code change starts with a failing test; limits per question stay the same.

## Changes, one task each

| # | Cause in Phase 3 | Change | Cost |
|---|---|---|---|
| 1 | Grading threw away a passage that had the answer (h3, h4) | The writer gets all evidence that grading did not reject, not only what it called useful | More tokens per answer |
| 2 | No new search for a missing part (h3, h4, h6, h8) | Code finds plan steps with no kept evidence and searches them again on the open web, if a round is left. It no longer depends on the AI asking | Up to 1 more AI call and 1 web search |
| 3 | The search words hid a good passage (h7, "in feet") | Each guide search also runs with the user's own question. Local search, no AI cost | A little more evidence |
| 4 | Temporary closures were missed (m6) | Opening-hours steps also search the web when the guide has the hours, so a closure notice can be found | 1 more web search for hours questions |
| 5 | A wrong idea is declined, not corrected (d3) | The writer may say what the evidence shows instead of the wrong idea, citing it | One prompt rule |

Then: run the development questions and the old hard questions once (about 90 Gemini requests),
read every answer, fix only what the tuning answers show, and repeat at most twice.

## Test and report

- Run `tra eval-agent` on the new questions twice for each system (about 70 Gemini requests).
- Read every answer against its evidence, as in Phase 3.
- Write `docs/reports/phase-3b-agent.md`: the result as it is, even if the agent still loses.
- A fresh reviewer checks the whole change at the end.

## Quota

About 400 Gemini requests in all, spread over 2 or 3 days, because Antara shares the 500 a day.
About 60 Tavily searches.
