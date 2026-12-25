# Progress

**Now:** Phase 6 steps 4 to 6 ([plan](docs/superpowers/plans/2026-12-23-phase-6-all-countries.md)), approved by the owner on 2026-12-24. Loaded: all 30 countries (19,781 guides), their facts, and the guide and facts of 189 other countries and territories ("basic coverage"). Weather is loading: `tra ingest climate` does about 35 places a run, about 4 minutes each; run it once a day until all are done.

**Next:** (1) the final scored runs (see "Running now" in the log): read every answer and add the scores to the [report](docs/reports/phase-6-all-countries.md); (2) finish the guides (31 of 108 new ones on 2026-12-25; the "64 of 108" in older notes wrongly counted the 33 from Phase 5) and read each new one against its sources; (3) finish the weather (83 of 298 places); (4) the owner approves Phase 6, then Phase 7.

**Phase 5** is done and approved, and every guide has now been checked against its sources ([report](docs/reports/phase-5-guides.md), [decisions](docs/reports/phase-5-decisions.md)). One thing is left for the owner: the template for the look.

**Owner's decisions (2026-12-23):** "Check latest" stays strict, so an entry rule is shown only when its page has a date from the last six months. The guides part of the Phase 6 plan is fine (taken as choice A, 108 guides), Qwen is the second checker, the place list stays as planned, and Personalise moves to Version 2.

**Useful:** `uv run --no-sync python D:/travel-agent-data/tmp/rewrite_wait.py PLACE...` rewrites guides and waits out the checkers' daily limits. Database copies in `D:\travel-agent-data`: `travel-before-guide-rewrite.sqlite`, `travel-before-guide-repair.sqlite`, `travel-before-redate.sqlite`, `travel-before-gap-rewrite.sqlite`, `travel-before-country-rewrite.sqlite` and `travel-before-phase-6.sqlite`; the search index from before Phase 6 is in `index-before-phase-6`. The copy of the project in `D:\Projects\travel-research-agent-phase-6` is no longer needed.

## Log
- **2026-12-15:** Design approved. Phase 1 plan approved. Project moved to drive D.

- **2026-12-15:** 2,680 guides and 35,659 listings stored for Japan, Thailand and India. Spot check: 30 of 30 values match their source.
- **2026-12-16:** The independent review and audit found 17 problems. All fixed, and guides reloaded: 2,686 guides and 35,730 listings. New spot check: 30 of 30 saved listing details match.
- **2026-12-16:** Climate saved for all 30 featured places. Agra was recalculated from Open-Meteo and all 12 months match.
- **2026-12-16:** Keys work. Models chosen after a ten-case test: [decision 001](docs/decisions/001-models-and-quotas.md).
- **2026-12-16:** The owner tried Phase 1 and approved it.
- **2026-12-16:** Local search works over 65,368 passages. Re-ranked search found 13 of 13 expected passages: [search scores](docs/reports/phase-2-search.md).
- **2026-12-16:** The owner approved the 20 development questions. The baseline was scored on them: [scores](docs/reports/phase-2-baseline.md) and [what reading them showed](docs/reports/phase-2-baseline-review.md).
- **2026-12-16:** The owner approved Phase 2. Five test searches showed that free web search can read official sites, and that official pages can be old.
- **2026-12-17:** The owner approved the Phase 3 plan. The 8 hard questions and the official sites list are written, and every answer was checked against the database or the official page.
- **2026-12-17:** Phase 3 tasks 2 to 6 are built: limits, planner, sources, grading, calculations and writing. Tried by a test script on six development questions: the four answers have the right numbers, and the other two were declined correctly.
- **2026-12-17:** `tra ask` works (task 7). Three new questions, in neither question file, were answered correctly against their evidence in 10 to 28 seconds with 3 AI calls each.
- **2026-12-17:** The owner approved the 8 hard questions and the official sites list.
- **2026-12-17:** Both systems answered all 28 questions twice. **The agent does not beat the baseline on the 8 unseen questions** (9 of 16 against 11 of 16). It does better at citing official sites (3 of 3 against 0 of 3): [what reading the answers showed](docs/reports/phase-3-agent.md).
- **2026-12-17:** A fresh review found no critical problem and eight important ones. All are fixed, each with a test: [list](docs/reports/phase-3-agent.md#changes-after-the-independent-review). The Gemini limit was reached before the fixes could be tried with real AI.
- **2026-12-19:** The fixed agent answered the 20 development questions: 16 of 16, no wrong claim found by reading. Wrote the Phase 3b plan and 8 new test questions, each checked against its stored source (Kenroku-en and the crafts museum also on the web; the museum's price has risen to ¥260, so the question asks only about closing days).
- **2026-12-19:** Phase 3b: kept unrejected evidence, searched again in code for missing parts, searched guides with the user's question, looked up hours on the web, corrected wrong ideas. Tuning: old hard questions 7-8 of 8 (were 6 and 3). Test: agent 13 of 16 by reading, baseline 13 of 16. New weakness: a fare question was declined as a live price (t6).
- **2026-12-20:** Fresh review of Phase 3b: no critical problems. Fixed repeated web searches for steps already answered, and corrected the report (t3 contradiction, t4 credit, a Phase 3 score the key change moved: agent 10 of 16, not 9). 492 tests pass.
- **2026-12-20:** Fixed all 7 review minors (Wikivoyage questions skip the hours web search, oldest dates first, dates inside guide text, one calculation per value, scores file labels, trace note, test gaps). 503 tests pass. The owner asked for the Phase 4 plan.
- **2026-12-20:** Owner approved the Phase 4 plan. Built: claims whose numbers are not in their evidence are removed; a Groq model checks every claim (supported, disputed or removed); `tra ask` shows "Couldn't verify", disputes and where questions are sent; medical, legal and emergency questions get a fixed message and the stored emergency numbers; 8 planted pages: 6 of 7 tested cases passed after fixes ([report](docs/reports/phase-4-attacks.md)). New weakness: the planner asked for the passport country although the question named it (a1). 545 tests pass.
- **2026-12-20:** Phase 4 built, reviewed and fixed (554 tests). Owner approved Phase 4. Open: the t4 key (Todai-ji ¥600 or ¥800); the planner asks for the passport country even when it is given (a1); a fare question is still declined as a live price (t6); the checker kept one wrong claim in 28 answers (c2).
- **2026-12-21:** Fixed a1 (the planner is told a named passport country; the attack now passes) and c2 (the checker removes a claim whose condition is not in its evidence; checked once live). Still open: the t4 key (owner) and t6 (found on test questions, not tuned on). 558 tests pass.
- **2026-12-23:** Phase 5 finished. All 33 guides rewritten with two checkers. Reading them found empty parts and entry rules without the word "visa" (an arrival card): both fixed in code, 670 tests pass. The owner approved Phase 6 steps 1 to 3, which are built in a separate copy.
- **2026-12-23:** Phase 6 steps 1 to 3 merged (740 tests). The 20 development questions: 19 right; m6 lost its hours because a museum page changed, not because of the code.
- **2026-12-24:** Phase 6 loading: 27 new countries, basic coverage of 189 more, and their facts. The Phase 5 guides nobody had read were checked: 9 of 1,387 claims changed.

- **2026-12-24:** A review of the day's code found four problems, all fixed: time zones linked to a page without hours, old warnings without a number had no date, basic countries kept old facts, and a wrong Wikidata ID was not named. Guide runs started before 11:10 that day use the older code, so run `D:/travel-agent-data/tmp/patch_guides.py --save` when they finish.
- **2026-12-24, first 11 Phase 6 guides read against their sources** (Vietnam, Hanoi, Ho Chi Minh City, Hoi An, Indonesia, Jakarta, Ubud, New Zealand, Brazil, Mexico, Canada): 6 claims taken out with reasons (old police numbers, an ID rule that was wrong, a medicine tip without its "might", an old age, two that left out "some" or "in markets") and 1 wrong citation corrected. The AI checker had passed all 7, so every new guide still needs reading.
- **2026-12-24, five more guides read** (South Africa, Egypt, Australia, United States, Portugal; 49 of 108 written): 4 claims taken out, and 1 entry rule. Yellow fever proof at the border was not known to the entry filter; it is now, with tests. No other saved guide had one.
- **2026-12-24, 27 check questions written** (`evals/country_checks.yaml`), waiting for the owner's review. Not run yet; `eval-agent` still needs an option for this file. Three stored details were out of date on the sights' own sites, and the key uses the official ones: Athens National Archaeological Museum €20 (stored €12), Museo Galileo €14 (stored €13), Clérigos Tower until 19:00 (stored 17:00). The Oaxaca museum's closing day rests on Wikivoyage alone.
- **2026-12-24, `www.canada.ca` added** to Canada's official entry sites. It was missing, so Canada's eTA pages could never count as official.
- **2026-12-24, Netherlands, Germany, Greece and Switzerland read** (55 of 108 written): no wrong claims. Loosely worded: "Western cuisine" in the Netherlands means the west of the country.
- **2026-12-24, United Kingdom and Singapore/Marina Bay read** (57 of 108 written): 1 claim taken out. The UK's Ebola notice named Uganda, whose outbreak was declared over in August 2026 (travelhealthpro.org.uk). The writer had also put `&pound;` for £, which the money rules could not see; every claim now turns such codes into their signs, with a test. No other saved guide had one.
- **2026-12-25, Spain, Italy, France, Maldives, Malaysia, South Korea and Turkey read** (64 of 108 written): 7 claims taken out. Italy's duty to identify Wi-Fi users ended in 2011 (2 claims); Irish Ferries from Rosslare to France is out of date; Gwanghwamun called a palace; a North Korean items rule is a border rule; underground cities "carved into fairy chimneys"; Spanish SIM phones without saying ID is needed. All were in Wikivoyage or lost a condition from it, and both AI checkers passed them.
- **2026-12-24, weather:** 83 of 298 featured places are saved. The day's limit was reached after Rotterdam; run it again on 2026-12-25.
- **2026-12-25, the 27 country checks, first run (blind): 13 of 27 by the first key, 16 of 27 after three answer patterns that refused right wordings were widened** (n10, n11, n17). Saved as `agent-countries.jsonl`. No answer stated a wrong current value as the answer, but New Zealand's also gave an old 28-day rule. Misses: n3 loose question; n4 and n15 right facts removed by the checker; n7 last entry 18:30 removed; n21, n22, n23, n26 declined by the strict entry rule; n24, n27 asked for a passport country; n25 no price.
- **2026-12-25, fixed after that run** (commit `fd55ca9`): the strict entry rule did not know ETAs, ESTAs, travel authorisations and traveller declarations, so three undated rules were shown (UK, New Zealand, Australia); they are now treated as entry rules. A price, time or rule cites only pages that give a number of it. HTML codes are turned into signs in every AI reply, searches included. The planner no longer asks for a passport country when a question names one permit. n3 and n7 were reworded. The checker on the 40 known claims: 1 of 16 wrong kept (was 2), 2 of 24 right removed (was 1).
- **2026-12-25, the 28 older questions on commit `fd55ca9`:** 21 of 24 facts questions right, 4 of 4 declines right. m6 is still missing its hours, h4 one train time, and h2 lost "coldest" and "wettest" because those claims cited no ranking (it was right before). The writer is now told to cite the ranking.
- **2026-12-25, final review of Phase 6:** 1 critical, 6 important and 3 minor findings, all fixed with tests (commit `199653e`, 872 tests). The critical one: "robbed in Granada, Nicaragua" gave Spain's emergency number. Details in the [report](docs/reports/phase-6-all-countries.md).
- **Running now:** `tra eval-agent --name countries-final --countries`, then `--name phase-6-final` (28 older questions), both on commit `199653e`. Until they end, change no agent code, questions or official sites, and load no weather. The runs wait out Groq's limit by themselves.
- **2026-12-25, guide writing made faster:** a guide now waits when a limit is reached and repeats only the refused call (before, it lost its finished checks). `gemini-3.1-flash-lite` is a third checker, for guides only: `tra write-guides --gemini-checker`. On the 40 known claims it made no mistake among the 16 wrong and 24 right ones, twice; it caught 4 of 16 wrong guide claims that the others had passed. Two writers run now, logs in `D:/travel-agent-data/tmp/guides-gemini.txt` and `guides-qwen.txt`. 49 of the 77 missing guides have their weather and can be written; 28 wait for it.
- **2026-12-25, two more faults found by reading the new guides:** pages that join headings ("See and do", "Eat & drink", "Fees and permits") lost those sections, so Sentosa's guide had no sights; and a timeout in Google's library, which now uses `httpx2`, ended a run instead of being tried again. Both fixed with tests (889 pass). Written guides with such a heading: Sentosa was rewritten; Jaipur's older guide still lacks its "Fees and permits".
- **2026-12-25, guides from the new checker, first 8 read** (Sentosa, Colombo, Kandy, Sigiriya, Kathmandu, Pokhara, Chitwan, and Jaipur again): 10 claims taken out, about one a guide; the checker had passed them all. Gemini also sent broken characters ("₹3,0006,000", "39.8 ƒC"): such a reply is now asked again. One stuck place no longer blocks a guide run. Guides read are listed in `D:/travel-agent-data/tmp/read-done.txt`.
- **Known limit:** a sight's own website is searched only when the question uses the guide's name for it ("Torre dos Clérigos", not "Clérigos Tower").
- **2026-12-24, Yogyakarta and Singapore/Chinatown read** (51 of 108 written): 1 claim taken out, an old "last eruption" of Mount Merapi.
- **2026-12-24, t4 key:** the owner chose ¥800, Todai-ji's official price, checked again that day. Saved answers rescored: agent run 2 and the Phase 4 run go from 2 to 3 of 8 by code; the baseline is unchanged.
- **2026-12-24, search index rebuilt:** 540,955 passages (14,321 from basic countries). `tra ingest basic` ran during the build, so every passage was compared with the stored guides afterwards: 0 differ, so the index was accepted.
- **2026-12-24, search found only 12 of 13** in the bigger index: the Leh airport passage had fallen to keyword rank 93, and only 30 were read. `CANDIDATES` is now 100: 13 of 13, same mean rank as before (0.82), cut-off still 0.41. A question now takes about 1 to 2 seconds longer to search. The margin is small (rank 93 of 100, score 0.415), so measure again if the index grows.
- **2026-12-24, Peru and Iceland showed an empty page:** the browser got a build older than basic coverage. Run `npm run build` in `web` after any change there. Both pages now open at 1280 and 375 px.
- **2026-12-24:** The computer slept from 11:27 to 12:49, which stopped one guide run and paused the weather. Turn on "Keep awake for this session" for long loads.

## Mistakes found and fixed
- **2026-12-24, prices and distances lost from the new countries.** The reader did not know templates such as EGP, TRY, mile and km/h, and left them out without a warning. Found by listing every dropped template before saving. Japan, Thailand and India had lost only one "ml".
- **2026-12-24, wrong or missing time zones.** Wikidata's lists left out New York's and Vancouver's time and gave Australia and Mexico one zone, and rules changed in 2026. 21 countries now use the time zone database, in `config/fact_overrides.yaml`. Wikidata also omitted English for the United States and gave France the CFP franc.
- **2026-12-24, eight weather points stood on hills or mountains** (Jeju 1,655 m, Rio 404 m, Annapurna 5,483 m). Found by comparing the heights of all 300 points with the land around them, before any was saved. Corrected in `config/climate_points.yaml`.
- **2026-12-24, facts load stopped by Wikidata's limit** (about 11 requests a minute). Ten countries are now asked for together, and the program waits as long as Wikidata says.
- **2026-12-15, Wikidata IDs missing for every place.** The reader expected a different file layout, and the test used the same wrong layout. Found by checking the real database. The test now copies the real layout, and `tra ingest guides` prints the count.
- **2026-12-15, misleading emergency number.** Wikidata describes Japan's 119 as fire only, but it is also the ambulance number, and it omits Thailand's tourist police. Emergency numbers now come from official pages in `config/fact_overrides.yaml`.
- **2026-12-16, data lost without a warning.** About 11,600 directions, 11,800 other names, 63 tables and parts of region lists were not saved. The spot check scored 30 of 30 anyway, because it only looked at saved values. Everything is now saved or counted in the coverage report.
- **2026-12-16, six Indian guides missing.** Malda, Gour, Pandua, Kakdwip, Jaynagar Majilpur and Palnadu had unclear or broken parent links. All are now loaded, and unclear links are reported.
- **2026-12-16, a wrong number.** "3 to 4 ft" was saved as "3 ft" in the Varanasi guide.
- **2026-12-16, Ko Samui's weather was about 3 °C too cool.** The guide's position is 481 m up in the island's hills. It now uses the airport's position, from `config/climate_points.yaml`. The heights of the other 29 places were checked and look right.
- **2026-12-16, the answer key accepted some wrong answers.** For example, it gave full marks for saying Ko Samui was drier than Phuket. Found by a fresh review. Values are now tied to their subject, and tests refuse a wrong example for every question with an answer.
- **2026-12-16, old web pages looked new.** Web results were dated the day they were read. They now say that the page's own date is unknown, and the baseline was run again.
- **2026-12-16, a stopped guide reload could leave an old search index in use.** Search now refuses until `tra index` is run.
- **2026-12-21, mixed bold and italics hid later headings in 10 guides.** A line such as `'''''futon'' bedding'''` made the wiki parser treat everything after it as one bold block, so Japan lost 32 sections (Stay safe, Stay healthy, Learn, Work and more were filed under Sleep), and Goa 13. Found while gathering guide material in Phase 5. The parser now leaves bold and italics as text (they were removed anyway); guides were reloaded and the index rebuilt (65,402 passages); search scores did not change.
- **2026-12-16, rare characters in web text could lose saved answers.** Saved runs now read them correctly, and a damaged file is refused, not overwritten.
- **2026-12-16, a paused test could continue with changed data.** It now refuses if the search index, stored facts or prompt changed.
- **2026-12-17, a fix that made an answer wrong.** Telling the answer writer today's date made it give the wrong rail pass price in 8 of 8 tests. The date was removed.
- **2026-12-17, the answer key accepted a wrong rail pass price.** It passed any answer that contained 50,000. It now refuses 53,000 as the answer.

- **2026-12-21, guide checks were refused by Groq (413).** Groq counts a request as its prompt plus the reply it may give. A guide check with 40 claims was 5,830 tokens and its reply was cut off at 3,072, so the retry counted 8,902, over the 8,000 a minute. Checks now measure the whole request, hold at most 10 claims, and cap the reply at 2,000 tokens.

## Known gaps in the agent
- When an official page announces a closure, the answer can give only the closure and leave out the normal hours for the open days (m6). It can also cite the wrong page although the right one was found; the checker then removes the claim, so a correct value is lost.
- It sometimes throws away evidence for one part of a question, and does not search again for it.
- It gives normal opening hours from guides and misses temporary closures.
- It can add a condition from the question to a source that does not state it, such as "bought online". Phase 4's claim check should catch this.
- It declines a question with a wrong idea in it, but does not explain what is wrong.
- Repeated AI calls can pass the limit of 8 calls or 120 seconds a little, and can leave no call for writing the answer.
- A price that the AI does not label as a price gets no date.
- Text in "Not found" is printed without a source check.
- Two answer key patterns (c2, c3) still depend on word order.
- A badly formed web address, such as one with a backslash, could be labelled official.

## Known small gaps
- Annapurna is a whole mountain region, so its weather is that of one trekking village, Chomrong (2,191 m).
- Some towns are also everyday words (Solo, Temple, Nice, Many). The simple baseline and the emergency-number lookup can take such a word for the town; each emergency number shows its country.
- Vietnam's guide says 200 V; the stored fact is 220 V.
- Dates of 12 festival entries, fax numbers and image names are not saved.
- Climate charts and exchange-rate boxes inside guides are not saved.
- A few map positions are wrong in Wikivoyage itself.
- Rainy days look too high in monsoon months, such as 31 for Mumbai in July. The averages match Open-Meteo, but its data comes from a weather model. Do not present them as exact counts.
- The ten model test cases are too easy to separate the best models.
- Weather and country facts are found only when a place name has its capital letter. This is still true for the baseline. The agent's planner writes place names itself.
- The baseline is already strong on the 20 questions, so Phase 3 needs harder measures, such as citing official sites.
- The agent leaves out guide passages with a re-rank score below 0.41. One development passage at 0.416 set that number, so it is not well tested.
- Thailand's immigration, national parks and railway sites are not on the official sites list, because they blocked the check or did not answer.
- Indian prices written as "1100/-" have no currency beside them, so the agent shows the parts and does not add them up.
- A correct decline is scored by its flag, so a decline with a blank or wrong explanation still counts.
- If web search fails for another reason than its limit during a scored baseline run, each try still uses one Gemini request before the run pauses.
