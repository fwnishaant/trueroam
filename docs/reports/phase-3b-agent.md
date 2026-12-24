# Phase 3b: the improved agent on 8 new questions

Written 2026-12-19. The scores made by code are in [phase-3b-scores.md](phase-3b-scores.md).
Each system answered the 8 new questions in `evals/test_questions.yaml` twice. The agent was not
changed after these answers were read. The last prompt changes (grading never rejects evidence
for answering only one part; a wrong idea is corrected, not declined) were made after the second
tuning run, so only a 3-try regrade of h4 checked them before this test.

## Result

| | Agent run 1 | Agent run 2 | Baseline run 1 | Baseline run 2 |
|---|---|---|---|---|
| Code's score: all expected facts | 5 of 8 | 2 of 8 | 5 of 8 | 4 of 8 |
| My reading: right answer | 7 of 8 | 6 of 8 | 7 of 8 | 6 of 8 |
| Numbers in the cited evidence | 66 of 66 | 62 of 62 | 38 of 42 | 33 of 37 |
| AI calls, tokens, web searches per question | 3.4, 8,760, 1.8 | 3.4, 8,731, 1.8 | 1, 4,680, 1 | 1, 4,663, 1 |

**The agent now ties with the baseline (13 of 16 each by my reading).** In Phase 3 it lost
(10 against 13). It costs about 3 times the AI calls and twice the tokens.

**Note added 2026-12-24:** the owner changed the t4 key from ¥600 (Wikivoyage, 2019) to ¥800 (Todai-ji's official site). Agent run 2 is then 3 of 8 by code and 7 of 8 by my reading, so the agent has 14 of 16 and the baseline still 13. The key was changed after the answers were seen, and one question decides it, so this does not show that the agent is better.

## Why the code's score is lower than my reading

My answer key for the new questions was too narrow in places. These answers are right, and the code
marked them wrong:

- t7: "closed on Thursdays in January" (the key wanted "January" before "closed").
- t8: the museum's fee and "not included" in two sentences; the rain amounts with the other place's
  name between them.
- t3 run 2: the White Temple prices in another word order.

Two places where I was generous, for both systems alike:

- t2 agent run 2 gives the difference (142.7 mm), which is what was asked, but not each amount.
- t6 baseline says there are no unreserved seats and gives the time, but not the reserved price.

Without these two, the agent has 12 and the baseline 11 of 16. Counting t3 agent run 2 as wrong
(see below), the strict count is 11 each.

## What changed, and what it did

| Change | Seen in the answers |
|---|---|
| Keep all evidence that was not rejected | Fewer missing parts. t8 and t1 used every place |
| Search again in code for missing parts | t3 run 2: also found that the White Temple costs 200 baht for foreigners since 1 January 2026, but still gave the total with the old prices (346 baht, not 396) |
| Search the web for opening hours | No clear effect. In t4, Todai-ji's own pages (price now ¥800) came from the planner's price search, not this change |
| Correct a wrong idea | t5 both runs: "the Shatabdi does not run on Friday", then the Taj Express times |

## Where each system went wrong

| Question | Agent | Baseline |
|---|---|---|
| t6 Kagayaki seat | **Both runs declined it as a "live ticket price" question.** The planner stopped it before any search | Right that no unreserved seats exist |
| t4 Nara | Run 2 gave only Todai-ji's official price (¥800), not Wikivoyage's ¥600 that was asked | Both runs: a fare of ¥1,280 from the web instead of Wikivoyage's ¥1,160, and no Todai-ji answer |
| t5 Friday train | Right | Run 2 left out the Taj Express |
| t3 White Temple | Run 2 says the ticket is 200 baht since 1 January 2026, then gives a total of 346 baht from the old prices. The key accepts it, but the answer contradicts itself | Right |

The t6 failure is a new weakness: the planner treats a question about a fare as a live price
question. It was found on test questions, so it is not fixed here.

## Known weaknesses after tuning

- The writer can still give a time for the wrong route (h4 in tuning: 1 of 3 retries).
- Answers are slower: middle time 7 to 12 seconds, against 2.5 to 7 for the baseline.
- When a guide and the web disagree, the agent may give the newer web value when the question asks
  for Wikivoyage's.

## Changes to answer keys after answers were read

Disclosed, as in Phase 3. Both systems are always scored with the same key.

- d3 accepts "zero ocean beaches" and "from the nearest coastline".
- h3 accepts 35-40 minutes, which Wikivoyage's Central Hokkaido guide gives.
- h8 accepts "¥1,000 for adults in Wikivoyage's Hiroshima guide".
- The new test keys were not changed. Their problems are described above.
- These changes also move one Phase 3 number: agent run 2 on the old hard questions goes from 3 to
  4 of 8 (h3), so the agent's Phase 3 total becomes 10 of 16, against the baseline's 11. The
  baseline does not change. Only the agent gained from the wider keys.

## Limits of this test

8 questions, two runs each, read by the person who wrote the questions and the agent.

## Changes after the independent review

- The code no longer searches the web again for a step whose question another step already
  answered, for a question already searched on the whole web, or after a web search failed. In the
  test runs these extra searches cost t4 and t8 one web search each. The answers above were made
  before this change.
- The review's smaller points were also fixed: no hours web search when the question asks for
  Wikivoyage; the oldest dates are shown first; a guide passage shows the dates written in it, not
  only the page's edit date; a calculation is not repeated when only capitals differ; the scores
  file names the test questions and leaves out empty rows; more tests.
- This report was corrected: the t3 contradiction, the t4 credit, the Phase 3 number that the key
  changes moved, and when the last prompt changes were made.
