# Phase 6: all countries

Finished on 2026-12-25. The owner approved the phase on 2026-12-25, on the condition that its open faults were fixed first. What was done is under "After the final version".

## What was built

- **27 more fully covered countries**, 30 in all: 19,781 Wikivoyage guides, 310,444 listings, and checked facts for each country (currency, plugs, emergency numbers, time zones).
- **Basic coverage of 189 other countries and territories:** their facts and their own Wikivoyage page. They are always labelled, and get no day plans and no AI text. Their Wikidata emergency numbers are not stored, because Wikidata's were found to be misleading before.
- **Official sites:** 161 sites and 59 emergency numbers, each with its source ([list](phase-6-sites.md)).
- **Search:** 540,955 passages. It still finds 13 of 13 expected passages. The margin is small for one of them (rank 93 of the 100 passages that are read again).
- **Guides:** all 108 new ones are written, beside the 33 from Phase 5: 141 guides with 6,587 claims (59 old facts were taken out of the older guides on 2026-12-25). Each claim has its sources, and all were read against them. **Correction:** earlier notes said "64 of 108", which wrongly counted the 33 older guides.
- **Weather:** saved for the first three places of each country, 90 of 90. Other places get theirs when their guide is first opened.
- **Checks:** [coverage](phase-6-coverage.md), and a [spot check](phase-6-spot-check.md) in which 54 of 54 saved values match their source.

## The 27 country questions

One question for each new country, in `evals/country_checks.yaml`. The owner approved them before the first run.

| Run | Right | Notes |
|---|---|---|
| First, blind | 13 of 27 | 16 of 27 after three answer patterns that refused right wordings were widened (n10, n11, n17) |
| Final version | 17 of 27 | 17 of 18 without entry rules, 0 of 9 entry rules: all 9 were declined by the strict rule. Not blind: fixes were made from the first run, and two questions (n3, n7) were reworded |

The 11 misses of the first run: right facts removed by the checker (n4, n7, n15); entry rules declined because their page has no recent date (n21, n22, n23, n26); a passport country asked for without need (n24, n27); no price found (n25); a loosely worded question (n3).

**It also showed three undated entry rules** (United Kingdom, New Zealand, Australia), because the strict rule did not know ETAs and traveller declarations. That is closed.

## The 28 older questions

The same 28 questions as in earlier phases. The agent was tuned on all of them, so this shows that nothing broke, not how good it is on new questions.

| Run | Facts questions right | Right to decline |
|---|---|---|
| Before the last fixes | 21 of 24 | 4 of 4 |
| Final version | 22 of 24 | 4 of 4 |

Every current fact cited an official site (3 of 3), and every number was in its evidence (116 of 116). The two misses:

- **m6, a wrong statement that the checker passed.** It says the Chichu Art Museum is "closed in January". Its page says closed from 12 January to 19 March 2027, so the start date was lost, and the opening hours are missing.
- **h8, a right price removed.** The tram company's ¥1,000 was found only on another site, and the question asks for the company's own.

### After the final version

Both misses were fixed (closing dates are kept; the tram company's own site counts as official), and the 28 questions were run once more, with the checker on Groq and Cloudflare: **21 of 24 facts questions right, 4 of 4 to decline.** That is one fewer than before. h8 is right now. The three misses each lost a right fact, and none states a wrong one:

- **m6:** the closing dates are right now, but the new rule removed the other museum's correct hours, because the sentence said "closed on January 1". Fixed after the run (commit `5dc641d`). Asked again, the hours were still "couldn't verify": the writer cited two pages that do not give them.
- **h1:** the checker refused the whole order, because the ranking was given only from highest to lowest. Fixed after the run: asked again, the answer has the order and all four amounts.
- **h4:** the checker refused "Ayutthaya to Lopburi, one hour", because the guide words it loosely. Not changed: a softer checker would let wrong claims through.

The whole set was not run again after these two fixes.

The answers also show times from travel blogs beside those of the guide (Chiang Mai to Pai, Shinjuku to Hakone). They are marked by their source, but are weak sources.

## The final review

A fresh reviewer read the whole phase. All ten findings are fixed, each with a test that failed first (872 tests pass).

- **Critical: another country's emergency number.** Towns of basic countries are not stored, so "I was robbed in Granada, Nicaragua" gave Spain's 112, and Hyderabad in Pakistan gave India's. Beside a basic country, a town elsewhere is now never used. No number is shown when the right one is not stored.
- **Important:** Canada's main government site was never seen as official ("www." was in the list). The strict entry rule missed "Electronic Travel Authority", ETIAS and landing cards, and let "20,000 baht in cash on arrival" pass as a price. Basic pages showed undated border rules without the word "visa". Two faults in choosing which pages a claim cites could lose a right claim or make an old rule look new.
- **Minor:** the Basque group ETA counted as an entry rule, "What is the currency of Georgia?" was declined without its reason, and web addresses in AI replies could be changed.

## A faster checker for guides

Groq's daily limit was the slow part: about 11 to 14 guides a day for each checker. Two faults made it worse. A guide stopped by a limit threw away its finished checks, and started again an hour later. It now waits and repeats only the refused call.

`gemini-3.1-flash-lite` was tested as a third checker, for guides only (`tra write-guides --gemini-checker`):

| Test | gemini-3.1-flash-lite | gpt-oss-120b | qwen3.8-27b |
|---|---|---|---|
| 40 known claims: wrong ones kept | 0 of 16 (two runs) | 1 or 2 of 16 | 3 of 16 |
| 40 known claims: right ones removed | 0 of 24 (two runs) | 1 or 2 of 24 | 0 of 24 |
| 16 wrong guide claims found by hand: caught | 4 | 0 (each had passed its checker) | 0 (the same) |
| 112 claims kept in those guides: removed | 0 | - | - |

The third row is unfair to the older two: these claims were chosen because one of them had passed each. It does show that the new checker still misses most subtle errors, so every guide is still read by hand. It also comes from the same maker as the writer, so the two may share blind spots. `gemma-4-31b-it` was tried too, but its service was busy (error 503).

## Problems found on the way

- Prices and distances in units the reader did not know (EGP, TRY, miles) were left out without a warning.
- Wikidata's time zones were wrong or missing; 21 countries now use the time zone database.
- Eight weather points stood on hills or mountains, one at 5,483 m.
- Basic countries showed an empty page because the website had not been built again.
- Pages that join two headings, such as "See and do", lost those sections in guides. Four featured places and three basic countries had no sights for that reason.
- Gemini sometimes sends broken characters: "₹3,000–6,000" became "₹3,0006,000", and no check saw it. Such a reply is now refused and asked again.
- Google's library changed its network package, so a timeout ended a run instead of being tried again.
- **The AI checkers pass wrong claims.** Reading the 64 guides found wrong, old or loosely copied claims in many of them, and they were taken out. Most errors were in Wikivoyage or lost a condition from it. Every new guide must be read.
- Three stored details were out of date on the sights' own sites: Athens' archaeological museum (€12, now €20), Museo Galileo (€13, now €14), Clérigos Tower (17:00, now 19:00).
- A price showed "as of" with the day Wikivoyage's page was last edited, though the price can be years older. It now says "guide edited". The scored runs still had the old label.

## Known limits

- **Most entry questions end with "check the official pages".** The owner chose the strict rule, and official pages rarely carry a recent date. After seeing 0 of 9 in the final run, the owner kept it (2026-12-25).
- "I come from Pakistan and was robbed in Goa" shows no number, because Pakistan has basic coverage. A missing number is safer than a wrong one.
- A country's guide has no "best months": climate is stored for places.

## Reading the last 28 guides

60 of about 1,380 claims were taken out, more than in earlier guides, because doubtful ones were also looked up on the web. Each is listed in its guide with the reason. Two copies of the same claims in the Mexico and Portugal guides went too.

- **Out of date in the source:** Quay in Sydney closed in February 2026; the Grand Canyon's North Rim lodge burned down in July 2025; Salvador's bus station moved in January 2026 and its São Francisco church is closed; Rio's city buses take another card; another company runs Egypt's sleeper trains.
- **Not complete:** the Grand Canyon's entrance fee left out the $100 more that visitors from other countries pay since 2026.
- **Wrong:** the height of Toronto's CN Tower, Africa's tallest building, and "no vaccination is required" for São Paulo.

**What this means:** Wikivoyage itself is old in places, and no checker that compares a claim with its source can see that. Only claims that looked doubtful were looked up, so other old details are surely still in the 141 guides, also in the ones read earlier. Prices show the date of the guide's last edit, which can be years after the price was written.
