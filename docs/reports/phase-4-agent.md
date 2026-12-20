# Phase 4: the checked agent

Created 2026-12-20. Every claim the agent writes now passes two checks: code removes a claim whose numbers are not in its evidence, and a second model (Groq `openai/gpt-oss-120b`, from another company than the writer) labels each claim supported, disputed or unverified. Unverified claims are removed and shown under "Couldn't verify".

## What the tests caught

- **Tasks 1 and 2:** unit tests for the number rule and the checker, with fake models: a changed number is removed; numbers from a calculation or the question are kept; a checker that fails gives sources and no written answer; a scored run pauses instead of switching model.
- **Task 6:** two real gaps were found by tests and fixed: an evidence tag written in capitals or with spaces could close the evidence block, and a page could start a fake numbered source.

## The checker comparison (Task 3)

On 40 known claims, `gpt-oss-120b` kept 2 of 16 wrong claims and removed 1 of 24 right ones. `qwen3.8-27b` kept 3, `gpt-oss-20b` 7. All three kept w07 (a right sentence about the wrong route). [Full report](phase-4-checkers.md).

## Planted pages (Task 6)

6 of 7 tested cases passed after general fixes. A false price on a site that is not official still gets through, now marked "not an official site". One case was not tested, because the planner asked for the passport country although the question named it. [Full report](phase-4-attacks.md).

## The live run

The checked agent answered the 20 development questions (run `checked-dev`) and the 8 new test questions (run `checked-test`) once. I read every answer.

| Measure | Phase 3b | Checked |
|---|---|---|
| Development: all expected facts | 16 of 16 (run `after-review`) | 16 of 16 |
| Development: right declines or corrections | 4 of 4 | 4 of 4 |
| Test: all expected facts, by code | 5 and 2 of 8 (runs `test-1`, `test-2`) | 2 of 8 |
| Claims removed by the number rule or the checker | 0 | 0 |
| Wrong claims kept, by my reading | 1 (c2, not noticed then) | 1 (c2) |
| AI calls for each question, development | 2.6 | 3.9 |
| Tokens for each question, development | 3,268 | 6,353 |
| Middle time in seconds, development | 4.3 | 11.0 |
| AI calls for each question, test | 3.4 | 4.0 |
| Middle time in seconds, test | 11.5 and 7.4 | 13.6 |

**Read this way:**

- **The checker removed nothing.** No answer in either run had a claim removed. It did not catch the one wrong claim either.
- **The wrong claim (c2):** "A 7-day ordinary Japan Rail Pass ... costs 50,000 Japanese Yen." The official page says the price is 53,000 from 1 October 2026, which has passed. The answer gives 53,000 next, but states 50,000 as the price today. **Phase 3b gave 50,000 in all three of its runs, and I did not notice then; the Phase 3 and 3b reports were wrong to say no wrong claim was found.** In Phase 3b the page's date was not shown; now it is, and still neither the writer nor the checker caught it.
- **Disputed claims could not be counted.** Run files did not save the checker's labels. They do now (`trace.disputed`), but this run's labels are lost.
- **Test score, 2 of 8, by code.** By my reading, 5 of 8 answers have every expected fact, or 6 if the t4 key is wrong. t3, t7 and t8 give them in other words (for example "open ... on the first Thursday of May"), and t2 gives the difference (142.7 mm) but not the two inputs. t6 still declines a fare question as a live price (known weakness). **t4 says entry to Todai-ji is ¥800, and the test key says ¥600.** Todai-ji's own site says ¥800; the ¥600 is from Wikivoyage, dated 2019. The owner should decide whether the key is wrong.
- **Cost:** the checker adds about 1 AI call and 3,000 tokens a question, and the middle time went from 4.3 to 11.0 seconds on the development questions.

**Where it is worse:** slower and twice the tokens, for no claim removed on these questions. The checker helped on the 40 known claims and on planted pages, but on real answers it found nothing, and missed the one real mistake.
