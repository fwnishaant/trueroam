# Phase 7: what went wrong in the final test

Created 2026-12-26. The scores made by code are in [phase-7-scores.md](phase-7-scores.md). This page is a reading by hand of all 160 answers, right and wrong, by the AI assistant that built the project. The owner has not checked it yet.

**In short:** on the 64 questions with an answer, the simple baseline found more facts than the agent. The agent was better at refusing, at citing official sites and at numbers that match their source. It is also twice as slow. Nothing was fixed or tuned between the two runs, and no answer key was changed.

## Targets

| Measure | Target | Agent | Baseline | Met by the agent? |
|---|---|---|---|---|
| Numbers that match the source | 95% | 253 of 259 (98%) | 154 of 169 (91%) | Yes |
| Claims supported by their citation | 95% | 59 of 60 (98%): 30 of 30 from answers, 29 of 30 from guides | not measured | Yes, in this small sample ([judges](phase-7-judge.md)) |
| Right to decline or correct | 90% | 16 of 16 | 14 of 16 | Yes |
| Multi-source, scored by code | higher than the baseline | 21 of 28 | 24 of 28 | **No** |
| Multi-source, read by hand | higher than the baseline | 26 of 28 | 24 of 28 | By 2 questions, too few to prove anything |

**How the claims were judged.** The owner marked claims 1 to 30 of [the sheet](phase-7-claims.md), all as supported. Two AI judges then marked them without seeing those marks. `gemini-3.1-flash-lite` agreed on 30 and `qwen3.8-27b` on 29, so they also marked the other 30 and found all supported. A claim counts only if both judges support it. Each claim had passed one checker when it was written, and at least one of the two judges was new to it. The one refusal (claim 13, "bring enough water and apply sunscreen") looks like the judge's mistake: it took the guide's advice to travellers for an order to the AI. It still counts as not supported.

What this does not show:

- The owner marked no claim as wrong, so the agreement does not show that the judges catch wrong claims. That was measured earlier on 40 known claims, 16 of them wrong: Gemini kept none of the wrong ones and Qwen kept 3 ([table](phase-6-all-countries.md)).
- With 1 refusal in 60, the true share could still be as low as about 92%.
- Only claims the user sees were sampled. The ones already removed by the checker are not in it.
- Supported means that the source says it, not that it is true today. The old Uffizi hours (claim 56) are supported by their source.

The baseline works out differences itself, and code counts those as "not in the evidence", so its 91% is partly unfair. The six numbers the agent missed all stand in refusal messages, not in claims.

| Cost for each question | Agent | Baseline |
|---|---|---|
| Middle time | 11.4 s | 5.6 s |
| AI calls | 3.8 | 1.0 |
| Tokens | 5,762 | 4,004 |
| Web searches | 0.8 | 1.0 |
| Tries | 1.0 | 1.0 |

## Code's score and the reading by hand

The answer keys refused some right wordings, such as "2,50 €". The same reading was used for both systems.

| All expected facts | Agent, code | Agent, by hand | Baseline, code | Baseline, by hand |
|---|---|---|---|---|
| Single-source (24) | 21 | 22 | 23 | 24 |
| Multi-source (28) | 21 | 26 | 24 | 24 |
| Current facts (12) | 7 | 9 | 11 | 12 |
| **Together (64)** | **49** | **57** | **58** | **60** |

The score made by code is the official one. The reading by hand explains it.

## The agent's 7 real failures

Two of them gave the traveller out-of-date information. The other five left something out or refused.

| Question | What happened | Where |
|---|---|---|
| f61 Kyoto tax | **Wrong answer:** ¥200. It is ¥400 since March 2026. The agent used an official tourism page from 2018. The baseline found the new amount on other websites, and our Kyoto guide has it too. Nothing told the agent that its page was eight years old, except the date it printed beside the answer. | Source |
| f59 Uffizi | **Out-of-date answer:** 08:15–18:50 from a guide edited in 2024. The right hours (8.15 am to 6.30pm) were found on the official page, but code removed them: it reads times with a colon ("6:30pm") and misreads times with a dot ("6.30pm"). | Checker (code) |
| f12 Monte Pascoal | Refused. The writer spelled "Á" as "%u00c1", and code read "00" and "1" as numbers with no source. | Writer and checker (code) |
| f24 Bluff | Left out 1909–1998. The writer's sentence said the boat was in use "at the museum", and the checker rightly refused that. | Writer |
| f35 Nepal and India | Refused. The stored fact for India names its zone (Asia/Kolkata) but not its offset, and code cannot subtract "+05:45". | Source and calculation |
| f36 Plugs | Gave the voltage, not the adapter. The plan looked up New Zealand only, so nothing showed Australia's plug. | Plan |
| f58 Van Gogh | Refused without searching. The plan took "from 1 January 2027" for a question about the future, but the price is published. | Plan |

## 8 right answers that the key refused

| Question | Why |
|---|---|
| f19, f56 | "2,50 €" and "21,- Euro" are written with a comma |
| f27 | "Cancun" without the accent |
| f32, f38, f48 | Right facts in another word order |
| f49 | The total (€12) and the day are right. The key also wanted the two single prices, which the question did not ask for |
| f62 | The price is given as "700 ج. م" (Egyptian pounds in Arabic). Right, but hard to read |

For the baseline the key refused two right answers: f19 (the same comma) and f60 ("CAD 12.25").

## The baseline's failures

| Question | What happened |
|---|---|
| f27 Cancún and Oaxaca | **Wrong answer:** 214 mm more. Stored weather says 77.1 mm |
| f33 Nepal rain | **Wrong answer:** named Pokhara as the wettest. Kathmandu is |
| f48 Oviedo and Tui | Left out the price of Santa Maria del Naranco |
| f49 Agrigento and Parma | Refused without need |
| f71 Queenstown metro | Named a bus, and did not say that there is no metro |
| f74 Volcano in the Netherlands | Counted as wrong, but it can be defended: Mount Scenery is in the Caribbean part of the Netherlands. Our key did not think of it |

It also declined five times with no reason given. The agent always gave one.

## Also seen

- Some reasons shown to the traveller are of no use, such as "A number is not in its evidence: 4" (f65, f12).
- When sources disagree, the agent sometimes lists both values without saying which is newer (f21: £6 and £5, £15.50 and £13).
- The official-site count (10 of 12 against 3 of 12) uses our own list of sites, which the agent also searches with. That helps the agent. Some official sites, such as the CN Tower's, are not on the list.

## What this does not show

80 questions are a small sample, and each system ran once. The questions were written from sources that both systems can search. Both runs ended on 2026-12-26. The first 20 of the agent's answers were given on 2026-12-25 and 26, before a daily limit paused the run.
