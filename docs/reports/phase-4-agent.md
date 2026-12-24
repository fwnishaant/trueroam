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
| Wrong claims kept, by my reading | 0 | 1 (c2, new) |
| AI calls for each question, development | 2.6 | 3.9 |
| Tokens for each question, development | 3,268 | 6,353 |
| Middle time in seconds, development | 4.3 | 11.0 |
| AI calls for each question, test | 3.4 | 4.0 |
| Middle time in seconds, test | 11.5 and 7.4 | 13.6 |

**Read this way:**

- **The checker removed nothing.** No answer in either run had a claim removed. Whether it marked the wrong claim below as disputed is not known, because the labels were not saved.
- **The wrong claim (c2):** "From October 1st, 2026, a 7-day ordinary Japan Rail Pass for an adult when bought online from the official site costs 53,000 Japanese Yen." The official site gives 50,000 online and 53,000 from an overseas agency; the 53,000 page it cites does not say "online". The answer's first claim, 50,000 online, is right, and Phase 3b gave only that one. The wrong claim is new: the date note now shows "Oct. 1st, 2026", and the writer added a second price from it. The checker kept it. (A first draft of this report had this backwards; the fresh review caught it.)
- **Disputed claims could not be counted.** Run files did not save the checker's labels. They do now (`trace.disputed`), but this run's labels are lost.
- **Test score, 2 of 8, by code.** By my reading, 5 of 8 answers have every expected fact, or 6 if the t4 key is wrong. t3, t7 and t8 give them in other words (for example "open ... on the first Thursday of May"), and t2 gives the difference (142.7 mm) but not the two inputs. t6 still declines a fare question as a live price (known weakness). **t4 says entry to Todai-ji is ¥800, and the test key says ¥600.** Todai-ji's own site says ¥800; the ¥600 is from Wikivoyage, dated 2019. The owner should decide whether the key is wrong.
- **Cost:** on the development questions the checker added about 1 AI call and 3,000 tokens a question, and the middle time went from 4.3 to 11.0 seconds. On the test questions it added 0.6 AI calls and tokens fell slightly (8,760 to 7,973), because fewer web searches were made.

**Where it is worse:** slower, and twice the tokens on the development questions, for no claim removed. The checker helped on the 40 known claims. On planted pages, the grader rejected the pages before the checker saw them, except a2, whose false price the checker kept. On real answers it removed nothing and kept the one wrong claim it was shown.

## After the review

Fixed after the live run, each with a test, so the run above used the earlier code:

- A number in full-width digits (１，６００円) or a time written 5pm against 17:00 or a date written 2026-10-01 against 1 October 2026 no longer removes a right claim.
- A checker that gives one claim two different labels now removes it.
- The checker's "other source" must be evidence it was shown.
- Japanese and Thai text counts as more tokens, so a big page is split into more check requests. Several big requests in a row still wait a minute each, because Groq allows 8,000 tokens a minute; if that wait would pass the 120-second limit, a scored run pauses instead.
- A paused scored run cannot continue after the checker model or the number rule changes.

## After Phase 4 was approved (2026-12-21)

- **c2:** the checker is told that a condition in a claim (how or where something is bought, for whom, from which date) must be stated by the same evidence. Checked once on c2's saved claims: the wrong 53,000 "online" claim is now removed, and the right 50,000 claim is kept. This was one live check, not a new full run.
- **a1:** the planner is told when the question names a passport country. See the [attack report](phase-4-attacks.md).
- **t4 (2026-12-24):** the owner chose ¥800, the official price. With that key the test score is 3 of 8 by code and 6 of 8 by my reading.
- **Not changed:** t6, because it was found on the test questions, which are never tuned on.
