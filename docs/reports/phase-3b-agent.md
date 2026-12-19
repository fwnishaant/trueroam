# Phase 3b: the improved agent on 8 new questions

Written 2026-12-19. The scores made by code are in [phase-3b-scores.md](phase-3b-scores.md).
Each system answered the 8 new questions in `evals/test_questions.yaml` twice. The agent was not
changed after these answers were read.

## Result

| | Agent run 1 | Agent run 2 | Baseline run 1 | Baseline run 2 |
|---|---|---|---|---|
| Code's score: all expected facts | 5 of 8 | 2 of 8 | 5 of 8 | 4 of 8 |
| My reading: right answer | 7 of 8 | 6 of 8 | 7 of 8 | 6 of 8 |
| Numbers in the cited evidence | 66 of 66 | 62 of 62 | 38 of 42 | 33 of 37 |
| AI calls, tokens, web searches per question | 3.4, 8,760, 1.8 | 3.4, 8,731, 1.8 | 1, 4,680, 1 | 1, 4,663, 1 |

**The agent now ties with the baseline (13 of 16 each by my reading).** In Phase 3 it lost
(10 against 13). It costs about 3 times the AI calls and twice the tokens.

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

Without these two, the agent has 12 and the baseline 11 of 16.

## What changed, and what it did

| Change | Seen in the answers |
|---|---|
| Keep all evidence that was not rejected | Fewer missing parts. t8 and t1 used every place |
| Search again in code for missing parts | t3: also found that the White Temple costs 200 baht for foreigners since 1 January 2026 |
| Search the web for opening hours | t4: Todai-ji's own site gives the hours, and its price is now ¥800. Run 1 gave both Wikivoyage's ¥600 and the official ¥800 |
| Correct a wrong idea | t5 both runs: "the Shatabdi does not run on Friday", then the Taj Express times |

## Where each system went wrong

| Question | Agent | Baseline |
|---|---|---|
| t6 Kagayaki seat | **Both runs declined it as a "live ticket price" question.** The planner stopped it before any search | Right that no unreserved seats exist |
| t4 Nara | Run 2 gave only Todai-ji's official price (¥800), not Wikivoyage's ¥600 that was asked | Both runs: a fare of ¥1,280 from the web instead of Wikivoyage's ¥1,160, and no Todai-ji answer |
| t5 Friday train | Right | Run 2 left out the Taj Express |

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

## Limits of this test

8 questions, two runs each, read by the person who wrote the questions and the agent.
