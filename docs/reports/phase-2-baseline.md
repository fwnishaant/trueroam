# Phase 2: baseline scores

Created 2026-12-16. The baseline is simple RAG: one guide search, one web search and one call to `gemini-3.5-flash-lite`. It has no planning, retries of weak searches, or checking. The Phase 3 agent must beat these scores.

| Question type | Questions | All expected facts | Expected facts | Right to answer or decline | Numbers in the cited evidence |
|---|---|---|---|---|---|
| Single-source | 6 | 6 of 6 | 9 of 9 | 6 of 6 | 13 of 13 |
| Multi-source | 7 | 5 of 7 | 19 of 21 | 7 of 7 | 33 of 34 |
| Current facts | 3 | 3 of 3 | 5 of 5 | 3 of 3 | 6 of 6 |
| Decline or correct | 4 | - | - | 4 of 4 | 1 of 1 |

Average AI time: 3.4 s. Average tokens: 4,149. Questions that needed another try: 1.

**What this does not show.** Code checks whether expected facts and numbers are present. It does not check whether each claim is supported by its source. A number that the AI calculated, or wrote in another form, also counts as not in the evidence. Twenty questions is a small sample, and they are used for tuning.

## Answers with a problem

### m1-phuket-samui

**Question:** Which had less rain in an average December from 2016 to 2025, Phuket or Ko Samui, and by how much?

- Numbers not in the cited evidence, or calculated: 87.3

**Answer:** Phuket had less rain in an average December from 2016 to 2025 than Ko Samui, by 87.3 mm (averaging 135.8 mm in Phuket compared to 223.1 mm in Ko Samui).

### m4-leh-january

**Question:** How cold is Leh in an average January, and what is the only way to get there in winter?

- Expected facts missing: 13.5

**Answer:** In January, Leh experiences very cold winter weather with average temperatures generally ranging from highs between -5.2°C and 2°C to nighttime lows between -13.4°C and -15°C (or reaching down to -24°C according to some ranges) [9, 22, 25, 26]. The only way to get to Leh in the winter is by plane [1, 24].

### m5-bangkok-pai

**Question:** I want to go from Bangkok to Chiang Mai by train and then on to Pai by minivan. How long does each part take?

- Expected facts missing: 3 hours

**Answer:** The train journey from Bangkok to Chiang Mai takes between 12 and 15 hours [1], or roughly 10 to 14 hours depending on the service [28, 31]. The minivan trip from Chiang Mai to Pai takes about 3 to 4 hours [2, 28, 29, 30].
