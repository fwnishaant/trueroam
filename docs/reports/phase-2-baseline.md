# Phase 2: baseline scores

Created 2026-12-16. The baseline is simple RAG: one guide search, one web search and one call to `gemini-3.5-flash-lite`. It has no planning, retries of weak searches, or checking. The Phase 3 agent must beat these scores.

| Question type | Questions | All expected facts | Expected facts | Right to answer or decline | Numbers in the cited evidence |
|---|---|---|---|---|---|
| Single-source | 6 | 6 of 6 | 9 of 9 | 6 of 6 | 17 of 18 |
| Multi-source | 7 | 6 of 7 | 18 of 19 | 7 of 7 | 37 of 38 |
| Current facts | 3 | 3 of 3 | 5 of 5 | 3 of 3 | 6 of 6 |
| Decline or correct | 4 | - | - | 4 of 4 | 1 of 1 |

Average AI time: 3.6 s. Average tokens: 4,141. Questions that needed another try: 2. Answers with no citation mark in the text: 5.

**What this does not show.** Code checks whether expected facts and numbers are present. It does not check whether each claim is supported by its source. A number that the AI calculated, or wrote in another form, also counts as not in the evidence. A number counts as in the evidence when any cited source has it, even if another was named. Twenty questions is a small sample, and they are used for tuning.

## Answers with a problem

### s2-majuli-ferry

**Question:** How long is the ferry ride from Nimati Ghat to Majuli, and when does the first ferry leave?

- Numbers not in the cited evidence, or calculated: 1.5

**Answer:** The ferry ride from Nimati Ghat to Majuli takes about 1 hour [1, 2, 22, 23] (or 1.5 hours [3], and 45 minutes according to some sources [25]). The first ferry leaves at 8:30 AM [1, 2, 21, 23] (with 8:30 AM in winters and 7:30 AM in summers specified in one source [22], and 6:30 AM in another [25]).

### m1-phuket-samui

**Question:** Which had less rain in an average December from 2016 to 2025, Phuket or Ko Samui, and by how much?

- Numbers not in the cited evidence, or calculated: 87.3

**Answer:** Phuket had less rain in an average December from 2016 to 2025. According to the monthly averages for 2016 to 2025, Phuket had 135.8 mm of rain compared to Ko Samui's 223.1 mm, meaning Ko Samui had 87.3 mm more rain (or Phuket had 87.3 mm less rain) [9, 10]. (Alternative multi-year averages from the evidence also show Phuket with less rain, such as 129 mm compared to Ko Samui's 215 mm [27]).

### m5-bangkok-pai

**Question:** I want to go from Bangkok to Chiang Mai by train and then on to Pai by minivan. How long does each part take?

- Expected facts missing: minivan 3 hours

**Answer:** The train from Bangkok to Chiang Mai takes about 12 to 15 hours [1], or 10 to 14 hours depending on the service [28], [31]. The minivan from Chiang Mai to Pai takes about 3 to 4 hours [2], [28], [29], [30], [31].
