# Phase 2: baseline answers read by hand

Claude read all 20 saved answers against the evidence they cite, on 2026-12-16. The owner has not checked this. The scores made by code are in [the baseline report](phase-2-baseline.md).

## Where the code's score is wrong

- **m5-bangkok-pai is correct.** It says the minivan takes "3 to 4 hours". The code accepted only "3 hours". By hand, 6 of 7 multi-source answers are complete, not 5. The code's score was left as it is, because changing the answer key after seeing the answers would not be fair.
- **m1-phuket-samui is correct.** 87.3 mm is a right calculation (223.1 - 135.8), not an unsupported number.

## Real weaknesses the agent should fix

| Weakness | Where |
|---|---|
| Current prices were right, but no answer cited the official site. All used travel blogs, or a 2024 guide note | c1, c2, c3 |
| It mixed blogs with our own data, so the result is vague: "-13.4 °C and -15 °C (or reaching down to -24 °C)" instead of -13.5 °C | m4 |
| It listed several conflicting times without saying which to trust | m7 |
| It gave facts with no citation mark in the text | s3, m1 |
| It used a blog for plugs and voltage, although the database has them | m2 |
| It added a claim from blogs that we did not check: the Chichu Art Museum is closed from 12 January to 19 March 2027 | m6 |

## What this means for Phase 3

The baseline is already strong on these questions, so counting expected facts leaves the agent little room to improve. Phase 3 also needs to measure:

1. How often a current fact cites an official site (baseline: 0 of 3).
2. How often each claim is supported by the source it cites.
3. Harder multi-source questions, where one search is not enough.
