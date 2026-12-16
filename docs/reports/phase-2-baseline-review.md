# Phase 2: baseline answers read by hand

Claude read all 20 saved answers against the evidence they cite, on 2026-12-16. The owner has not checked this. The scores made by code are in [the baseline report](phase-2-baseline.md).

## Two runs

| Run | All expected facts, on 16 questions with an answer | Decline or correct |
|---|---|---|
| First | 14 of 16 | 4 of 4 |
| Second (the one to beat) | 15 of 16 | 4 of 4 |

The second run was needed because the first told the AI that every web page was dated the day it was read. It now says "fetched 2026-12-16, page date unknown". The one extra point, for Leh in January, may be chance: the AI's answers and the web results change between runs. A difference of one question therefore proves nothing.

The answer key was also made stricter after the first run, because a review showed it accepted some wrong answers. The expected facts are the same. Each value must now be next to its subject, and every question has a wrong example that the tests must refuse. The first run still scored 14 of 16 with the stricter key.

## Where the code's score is wrong

- **m5-bangkok-pai is correct.** It says the minivan takes "3 to 4 hours". The key accepts only "3 hours". By hand, all 16 have their expected facts. The key was not loosened after seeing the answers, because that would not be fair.
- **m1-phuket-samui is correct.** 87.3 mm is a right calculation (223.1 - 135.8), not an unsupported number.
- **s2-majuli-ferry is supported.** Its "1.5 hours" is written as "1½ hr" in the guide.

## Real weaknesses the agent should fix

| Weakness | Where |
|---|---|
| Current prices were right, but no answer cited the official site. They cite blogs, a video and a 2024 guide note | c1, c2, c3 |
| It lists several conflicting values without saying which to trust | s2, m3, m4, m7 |
| It mixes blogs with our own weather data, such as a high of "-5.2 °C to 1.9 °C" | m4 |
| No citation mark in the text | s3, c1, c2, c3, d3 |
| It gives an old guide price without warning that it may have changed | s3 |
| It declined correctly, but the answer was blank, with no explanation | d2, d4 |
| It repeats blog claims that we did not check, such as extra ambulance numbers | s4 |
| It cited a blog for the Chichu Art Museum closing dates. They are right: the [official site](https://benesse-artsite.jp/en/news/20260525-3517.html) says the same | m6 |

## What this means for Phase 3

The baseline is already strong on these questions, so counting expected facts leaves the agent little room to improve. Phase 3 also needs to measure:

1. How often a current fact cites an official site (baseline: 0 of 3).
2. How often each claim is supported by the source it cites.
3. Harder multi-source questions, where one search is not enough.
