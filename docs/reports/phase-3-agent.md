# Phase 3: does the agent beat the baseline?

**Not on questions it has never seen.** The agent cites better sources and gives clearer answers. But on the 8 hard questions it left out parts more often than the simple baseline did.

Claude read every answer of both systems on 2026-12-17. The owner has not checked this. The scores made by code, with every problem answer, are in [the score report](phase-3-scores.md).

## Scores made by code

Each system answered all 28 questions twice. Both used `gemini-3.5-flash-lite`. The agent's code and prompts did not change between its two runs.

| Questions with every expected fact | Agent 1 | Agent 2 | Baseline 1 | Baseline 2 |
|---|---|---|---|---|
| 8 hard questions, never used for tuning | 6 | 3 | 5 | 6 |
| 16 development questions, used for tuning | 16 | 16 | 12 | 12 |
| The same 16, with the answer key from before tuning | 14 | 16 | 12 | 12 |
| Current facts that cite an official site, of 3 | 3 | 3 | 0 | 0 |

Note added 2026-12-20: Phase 3b widened the h3 key to accept 35-40 minutes. With that key agent run 2 has 4 of 8, so the agent's total is 10 of 16. See [phase-3b-agent.md](phase-3b-agent.md).

The hard questions are the fair test. Together the agent got 9 of 16 and the baseline 11 of 16. With so few questions this does not prove that the baseline is better, but it does not show that the agent is.

## Where the code's score is wrong

| Answer | What reading shows |
|---|---|
| h8, baseline, both runs | **Right.** All three prices are there. The key did not accept the order of the words |
| h3, agent 2 | **Right.** It gives 35 to 40 minutes from another Wikivoyage guide. The key has 45 minutes from the Sapporo guide |
| h8, agent 1 | One fact more than scored, but still incomplete: the tram company's price is missing |
| m6, baseline 1 | **Right, and better than the agent.** See below |
| m6, agent, both runs | **Scored right, but it would mislead.** The Chichu Art Museum is closed from 12 January to 19 March 2027, as [its operator says](https://benesse-artsite.jp/en/news/20260525-3517.html). The agent gives the normal hours from an undated guide. Our answer key has the same gap |
| m7, baseline, both runs | The key has the guide's 2 hours 30 minutes. The baseline gives 2 hours 25 minutes from the bus company's group, which is probably newer |
| m3, m4, m5, baseline | It mixes the guide with other websites into wider ranges, such as "80 to 90 minutes". Less exact, but not simply wrong |
| c2, agent 1 | Scored right, but its second claim is **not supported**. It says ¥53,000 is the online price. The page does not say that |

Corrected by hand, the hard questions are **agent 10 of 16, baseline 13 of 16**. Most of the agent's lead on the development questions comes from tuning, and from a key that was written from our stored guides.

## What the agent does better

- Current prices cite the official site: 3 of 3 in both runs, against 0 of 3. These were tuning questions, and their sites are on the list that the agent searches first. On the hard questions h5, h6 and h8, the sight's or company's own site was cited in 4 of 6 agent answers and 2 of 6 baseline answers.
- Every number was in its cited evidence or calculated by code. The score says 99 of 99 and 96 of 96, but 27 and 30 of those are dates that code adds to claims. Without them it is 72 of 72 and 66 of 66. This does not prove that every claim is supported, as c2 shows.
- It gives one clear value where the baseline lists several. For Phuket's rain, the baseline added two other differences from blogs.
- Every price and opening time has a date, or says that none was found.
- It uses about a quarter as many web searches, and slightly fewer tokens.

## What it does worse, and why

| Weakness | Cause, from the saved traces | Where |
|---|---|---|
| Leaves out a part of the question | Grading threw away a passage that had the answer | h3 run 1, h4 run 2 |
| Does not look again for the missing part | Grading did not ask for another search | h3 run 1, h4 and h6 run 2, h8 run 1 |
| Does not find a good passage | The search asked for the height "in feet", and the guide gives metres. "How high is Keylong?" finds the passage with a score of 0.89. With "in feet" it is not found at all | h7 run 2 |
| Misses temporary closures | Opening hours come from the stored guide unless the question says "now" or "today" | m6 |
| Does not correct a wrong idea | It says that no source was found. The baseline says that Chiang Mai is inland | d3 |
| Slower | 2.8 AI calls instead of 1. The middle time was 6.6 and 20.2 seconds, against 4.5 and 5.7. Gemini was slower during the second run | all |

Nothing was changed after these answers were read.

## Tuning, on the 20 development questions only

| Round | Score | Change made after it |
|---|---|---|
| 1 | 16 of 16, 4 of 4 | The writer was told today's date, because it wrote "will cost" about a past change. A decline now says what was searched for |
| 2 | 15 of 16, 4 of 4 | The date made the rail pass answer wrong in 8 of 8 tests, so it was removed. A source that states the exact case now comes first |
| 3 | 16 of 16, 4 of 4 | None. Everything was frozen here |

These scores use the final key. With the key from before tuning, rounds 2 and 3 scored 15 and 13.

**The answer key was changed after seeing agent answers.** This was before the comparison runs, and only for development questions. Three patterns now accept right wordings they had refused (m2, c1, c3). One now refuses a wrong answer it had accepted (c2). The change helps only agent run 1. Phase 2 decided not to loosen a key after seeing answers, so scores with both keys are shown above.

## Changes after the independent review

A fresh reviewer found no critical problem and eight important ones. One was a wrong cause in this report (h7), now corrected. The others are fixed in the code, each with a test that failed first:

- If a limit stopped the first evidence check, the answer said that no source was found. It now says that the sources could not be checked. A scored run now pauses when a busy service caused it.
- Entry and safety claims from a blog could pass with words such as "eVisa", or beside an unrelated guide.
- "Kōchi" in Japan led to Kochi in India. A name in two countries is no longer guessed.
- Dates such as "March 2019", and Thai and Japanese dates, were missed.
- "2 hours 30 minutes" could be read as 30 hours in a calculation.
- A second evidence check could drop what the first one had found.
- Failures and use of the backup model were not shown to the user.
- Invented source numbers inside a sentence could be printed.

**The scores above are from before these fixes.** On 2026-12-19 the fixed agent answered the 20 development questions once: 16 of 16 with all expected facts, 4 of 4 right declines, 2.6 AI calls and a middle time of 4.3 seconds. I read every answer and found no wrong claim. **Correction (2026-12-20):** c2 was wrong: it gave the Japan Rail Pass as 50,000 yen, but the official price is 53,000 from 1 October 2026. See [Phase 4](phase-4-agent.md). d3 is still declined instead of corrected.

## Limits of this test

- 28 questions are few, and each answer changes from run to run. The agent's own two runs differ by 3 of 8.
- The hard questions have now been read closely. They cannot be a fair test of fixes for the problems above. That needs new questions.
- Agent run 2 paused after 3 answers, because the computer went to sleep. It continued with the same settings.
