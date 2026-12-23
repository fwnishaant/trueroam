# Phase 6: All Countries Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** waiting for the owner. Nothing here is built. It starts only after the owner approves Phase 5 and this plan.

**Goal:** All 30 countries work the way Japan, Thailand and India do now, and every other country opens with "Basic coverage".

**Architecture:** No new parts. The same commands load more countries from the Wikivoyage dump already on disk. The work is in checked lists (places, official sites, emergency numbers), in code that still assumes three countries, and in slow background runs that respect free limits.

**Tech Stack:** as in Phase 5. No new dependencies.

**Spec:** `docs/superpowers/specs/2026-12-15-travel-research-agent-design.md` (sections 4, 5, 9 row 6).

## Decisions for the owner

1. **How many guides to write in advance.** Groq's free limit allows about 11 to 14 guides a day with one checker. **Owner, 2026-12-23:** fine with this part (taken as A), and Qwen may check guides beside the first model (`--second-checker`). Groq limits each model separately, so A should take about 4 to 5 days. That is an estimate.

   | Choice | Guides | Days of Groq's allowance |
   |---|---|---|
   | **A (recommended):** each country, plus the first 3 places in its list | 108 | about 8 to 10 |
   | B: each country, plus all its featured places | 295 | about 21 to 27 |

   With A, every other place still opens, and its guide is written when someone presses "Write it now" (about 80 seconds). A changes the design, which says all featured guides are ready in advance. `tra write-guides --all` can write the rest later.
2. **"Personalise"** (adapt a guide to month, trip length and interests). **Recommended:** move it to Version 2. It needs a whole trip written and checked, which does not fit in 8 AI calls.
3. **The place list** in Task 1. Please read it and change any place you like.

## What was measured (2026-12-23, trial run in memory, nothing saved)

| | Now | All 30 countries |
|---|---|---|
| Guides | 2,686 | 19,778 (the United States alone has 6,602) |
| Text | 19 million letters | about 142 million (US part estimated from 300 guides) |
| Search passages | 65,402 | about 490,000 (estimate) |
| Index on disk | 0.5 GB | about 3.7 GB (drive D has 297 GB free) |
| Building the index | - | about 11 minutes of embedding (8,000 passages took 10.8 s) |

- **Climate:** 268 places at 35 a day is about 8 days, in the background.
- **Honolulu is not found.** Wikivoyage puts Hawaii under Polynesia, not the United States.
- **1,343 short names find nothing,** such as "Queenstown", because the guide is called "Queenstown (New Zealand)". Taking the only guide that fits is not safe: "Norway" would open Norway in Maine, and "Cartagena" the one in Spain, not Colombia.
- **Finding place names in a question** takes 1.3 s the first time and 0.06 s after that. No change needed.
- **191 other countries and territories** have a country guide for basic coverage.

## Global Constraints

- Zero spend, no payment card, everything on drive D. Tests use no network, GPU or AI quota.
- Gemini 500 requests a day, shared with the owner's Antara app. Groq 100 requests a day and 8,000 tokens a minute. Tavily 1,000 searches a month. Scored runs pause at a limit and never switch models. A guide is checked by one model from start to end, and names it.
- Missing data stays missing. An official site goes in the list only after it was opened and who runs it was confirmed.
- Entry rules stay strict (owner, 2026-12-23): shown only when the page has a date from the last six months.
- Never tune on `evals/test_questions.yaml` or the 80 held-back questions.
- Copy the database to `D:\travel-agent-data\travel-before-phase-6.sqlite` before the first load.
- Japan, Thailand and India are not reloaded. Their guides and scores must stay the same.
- Stop at any task whose numbers differ by more than 10% from the table above, and find out why.

## Review Focus

1. A short name ("Córdoba", "Queenstown", "Cartagena") must not silently pick a place in the wrong country. Test in Task 2.
2. A date such as 12/08/2026 means December in the US and August elsewhere. An entry rule must not look recent because of the wrong reading. Test in Task 2.
3. A question that names no country must not search the official sites of 30 countries. Test in Task 2.
4. A basic-coverage country must never look fully covered: no day plans, no AI guide, and its label always visible. Test in Task 5.
5. A guide written before its climate is saved would have no "best months". Test in Task 4.

---

### Task 1: The countries and places

**Files:**
- Modify: `config/countries.yaml`, `config/parent_overrides.yaml`
- Test: `tests/ingest/test_pipeline.py`

The first three places of each country are the ones written in advance under choice A.

```yaml
Vietnam: [Hanoi, Ho Chi Minh City, Hoi An, Da Nang, Hue, Sa Pa, Ha Long Bay, Nha Trang, Phu Quoc, Da Lat]
Indonesia: [Jakarta, Ubud, Yogyakarta, Kuta, Labuan Bajo, Gili Islands, Lombok, Bandung, Medan, Borobudur]
Singapore: [Singapore/Chinatown, Singapore/Marina Bay, Singapore/Sentosa and Harbourfront, Singapore/Little India, Singapore/Orchard, Singapore/Riverside, Singapore/Bugis, Singapore/East Coast, Singapore/North and West, Singapore/Balestier]
Sri Lanka: [Colombo, Kandy, Sigiriya, Galle, Ella, Anuradhapura, Nuwara Eliya, Unawatuna, Trincomalee, Jaffna]
Nepal: [Kathmandu, Pokhara, Chitwan National Park, Bhaktapur, Patan, Lumbini, Annapurna, Nagarkot, Namche Bazaar, Janakpur]
United Arab Emirates: [Dubai, Abu Dhabi, Sharjah, Al Ain, Ras al Khaimah, Fujairah, Ajman, Hatta, Liwa Oasis, Umm al Quwain]
Turkey: [Istanbul, Göreme, Antalya, Ankara, Izmir, Bodrum, Fethiye, Konya, Pamukkale, Selçuk]
South Korea: [Seoul, Busan, Jeju, Gyeongju, Incheon, Jeonju, Daegu, Suwon, Sokcho, Andong]
Malaysia: [Kuala Lumpur, George Town (Malaysia), Langkawi, Malacca, Kota Kinabalu, Kuching, Ipoh, Cameron Highlands, Johor Bahru, Tioman]
Maldives: [Malé, Ukulhas, Thoddoo, Rasdhoo, Baa, Addu, Kaafu, Kuredu]
France: [Paris, Nice, Lyon, Marseille, Bordeaux, Strasbourg, Mont Saint-Michel, Avignon, Chamonix, Toulouse]
Italy: [Rome, Venice, Florence, Milan, Naples, Pisa, Bologna, Cinque Terre, Amalfi, Palermo]
Spain: [Madrid, Barcelona, Seville, Granada, Valencia, Bilbao, Toledo, "Córdoba (city, Spain)", San Sebastián, Palma de Mallorca]
United Kingdom: [London, Edinburgh, Bath, York, Oxford, Cambridge, Liverpool, Glasgow, Cardiff, Belfast]
Switzerland: [Zurich, Lucerne, Interlaken, Geneva, Zermatt, Bern, Basel, Lausanne, Lugano, Montreux]
Greece: [Athens, Santorini, Mykonos, Thessaloniki, Rhodes, Heraklion, Delphi, Corfu, Chania, Nafplio]
Germany: [Berlin, Munich, Hamburg, Cologne, Frankfurt, Heidelberg, Dresden, Nuremberg, Rothenburg ob der Tauber, Füssen]
Netherlands: [Amsterdam, Rotterdam, The Hague, Utrecht, Delft, Maastricht, Haarlem, Leiden, Groningen, Giethoorn]
Portugal: [Lisbon, Porto, Sintra, Lagos (Portugal), Faro, Évora, Coimbra, Funchal, Braga, Ponta Delgada]
United States: [New York City, San Francisco, Grand Canyon, Los Angeles, Las Vegas, "Washington, D.C.", Chicago, Miami, New Orleans, Honolulu]
Australia: [Sydney, Melbourne, Cairns, Brisbane, Perth, Adelaide, Hobart, Gold Coast, Darwin, Alice Springs]
Egypt: [Cairo, Luxor, Aswan, Alexandria, Cairo/Giza, Hurghada, Sharm el-Sheikh, Dahab, Siwa, Abu Simbel]
South Africa: [Cape Town, Johannesburg, Kruger National Park, Durban, Pretoria, Stellenbosch, Knysna, Port Elizabeth, Hermanus, Bloemfontein]
Canada: [Toronto, Vancouver, Banff, Montreal, Quebec City, Ottawa, Victoria (British Columbia), Calgary, Halifax, Niagara Falls (Ontario)]
Mexico: [Mexico City, Cancún, Oaxaca (city), Guadalajara, Playa del Carmen, Tulum, San Miguel de Allende, Mérida (Mexico), Puerto Vallarta, Guanajuato]
Brazil: [Rio de Janeiro, São Paulo, Salvador, Foz do Iguaçu, Brasilia, Recife, Florianopolis, Manaus, Paraty, Ouro Preto]
New Zealand: [Auckland, Queenstown (New Zealand), Rotorua, Wellington, Christchurch, Dunedin, Wanaka, Taupō, Napier, Kaikoura]
```

The Maldives have 8 places, because its other guides are too short (under 3,000 letters).

- [ ] **Step 1: Write the failing test** `test_hawaii_belongs_to_the_united_states`: with the real `config/parent_overrides.yaml`, a "Honolulu" page under "Oahu" under "Hawaii" (whose own parent is "Polynesia") is assigned to "United States".
- [ ] **Step 2:** Run it. Expected: FAIL, no country.
- [ ] **Step 3:** Add `Hawaii: United States` to the parent overrides, with a comment saying why, and the list above to `countries.yaml`.
- [ ] **Step 4:** Run the suite, then a trial build in memory. Expected: every featured place is found in its country, and guide counts match the table within 10%. Correct any title Wikivoyage has renamed.
- [ ] **Step 5: Commit** `feat: the 30 countries and their featured places`.

### Task 2: Code that assumes three countries

**Files:**
- Modify: `src/travel_agent/agent/plan.py`, `sources.py`, `calculate.py`, `write.py`, `src/travel_agent/guides/write.py`
- Test: `tests/agent/test_plan.py`, `test_sources.py`, `test_calculate.py`, `test_write.py`, `tests/guides/test_write_guides.py`

**Interfaces:**
- `match_places(names: list[str], titles: dict[str, str], guides: Mapping[str, PlaceSummary] | None = None) -> tuple[list[str], list[str]]`. With `guides`, a short name is matched only when the same list also names its country, and exactly one guide there fits. A city wins over a region or province of the same name.
- The planner is told to add the country to `places` when the question names it.
- Produces: `MONEY_SIGN: re.Pattern` in `calculate.py`, built from `UNITS`. `_FEE` (`agent/write.py`) and `_MONEY` (`guides/write.py`) use it, so a currency is added in one place.

- [ ] **Step 1: Write the failing tests:**
  - `test_a_short_name_with_its_country_is_found`: ["Queenstown", "New Zealand"] → "Queenstown (New Zealand)"; ["Córdoba", "Spain"] → the city, not the province.
  - `test_a_short_name_alone_is_not_guessed`: ["Queenstown"] and ["Cartagena"] → unknown, even when only one guide with that name is stored.
  - `test_the_planner_covers_the_whole_world`: the planner's system text names no single country as its limit.
  - `test_no_country_named_means_no_official_list`: a web step with no known place searches the open web once and does not send 30 countries' sites.
  - `test_every_currency_is_known_as_money`: "12 euros", "€12", "£8", "CHF 20", "AED 50", "Rs 300", "₩9,000", "RM 15", "R$ 40", "50 lira", "20 rand", "100 pesos" and "₫50,000" are all money.
  - `test_money_of_two_currencies_is_not_compared`: "$" from Canada and the US gives no calculation.
  - `test_an_unclear_date_takes_the_older_reading`: read in December 2026, `month_of("12/08/2026")` gives (2026, 8), and `month_of("25/11/2026")` still gives (2026, 11).
  - `test_korean_dates_are_read`: "2026년 12월 1일" → (2026, 12).
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3: Implement.** An unclear numeric date (both parts 12 or less) takes the earlier month. Currencies: euro, pound, Swiss franc, dirham, lira, won, ringgit, rufiyaa, dong, rupiah, Sri Lankan and Nepalese rupee, Egyptian pound, rand, real, peso, and the US, Canadian, Australian, New Zealand and Singapore dollars.
- [ ] **Step 4:** Run the whole suite. Then answer the 20 development questions once (`tra eval-agent`). Expected: no answer that was right before is wrong now. This also tests the Phase 5 changes to the agent, which were never scored.
- [ ] **Step 5: Commit** `feat: the agent works for every country`.

### Task 3: Official sites and emergency numbers

**Files:**
- Modify: `config/official_sites.yaml`, `config/fact_overrides.yaml`
- Create: `docs/reports/phase-6-sites.md`
- Test: `tests/test_config.py`

- [ ] **Step 1: Write the failing test** `test_every_country_has_checked_sites_and_numbers`: each of the 30 countries has at least one `entry` site, one `advice` site and one emergency number with a source and a date. No site is a bare public ending such as `gov.uk` or `go.kr`, unless a comment says it is meant.
- [ ] **Step 2:** For each of the 27 countries, open the foreign ministry or immigration site, the e-visa site if there is one, the tourism board, the weather service and the main railway. Record who runs it, the page that shows it, and the date. A site that is blocked or unclear is left out and listed in the report.
- [ ] **Step 3:** Read emergency numbers from GOV.UK's "getting help" page or the country's own page. For the United Kingdom use its own official page.
- [ ] **Step 4:** Run the test. Expected: PASS. A country that truly has no confirmable site is reported to the owner, never filled with a weaker one.
- [ ] **Step 5: Commit** `feat: official sites and emergency numbers for 27 countries`.

### Task 4: Load the data

**Files:**
- Modify: `src/travel_agent/cli.py`, `src/travel_agent/ingest/climate.py`, `src/travel_agent/reports/coverage.py`
- Create: `docs/reports/phase-6-coverage.md`, `docs/reports/phase-6-spot-check.md`
- Test: `tests/test_cli.py`, `tests/ingest/test_climate.py`, `tests/reports/test_coverage.py`

- [ ] **Step 1: Write the failing tests:**
  - `test_climate_follows_the_order_of_the_list`: the first three places of every country come before any fourth place.
  - `test_a_guide_waits_for_its_climate`: `write-guides` skips a place with no climate and says so, unless its climate is known to be unavailable.
  - `test_write_guides_takes_the_first_three`: by default the countries and their first three places; `--all` takes every featured place. The 30 places already written stay.
  - `test_opening_a_new_place_fetches_its_climate`: "Write it now" gets the climate first. If Open-Meteo fails, the guide is still written and says "Best months: Not available".
  - `test_reports_are_named_for_their_phase`: the new reports do not overwrite the Phase 1 files.
- [ ] **Step 2:** Run them (FAIL), implement, run the suite (PASS), commit `feat: load climate and guides in list order`.
- [ ] **Step 3:** Copy the database. Run `tra ingest guides` with `--country` for each of the 27 countries, then `tra ingest facts`, then `tra index`. Time each. Search does not work until the index is finished.
- [ ] **Step 4:** Check that nothing old changed: `tra eval-search` finds 13 of 13 passages. If the larger index pushes any out, find the cause before going on, and never lower the 0.41 cut-off without showing the owner.
- [ ] **Step 5:** Compare Wikidata's facts for all 27 countries with each country guide: currency, plugs, voltage, driving side, calling code. Correct wrong ones in `fact_overrides.yaml` with a source.
- [ ] **Step 6:** Start `tra ingest climate` in the background, once a day until done. Check the height of each weather point against the place, as for Ko Samui in Phase 1.
- [ ] **Step 7:** Write the coverage report. Compare 54 random values (2 per new country) with Wikivoyage. Expected: 54 of 54; any miss is a bug to fix first.
- [ ] **Step 8: Commit** `docs: coverage and spot check for 30 countries`.

### Task 5: Basic coverage for the other countries

**Files:**
- Modify: `src/travel_agent/ingest/pipeline.py`, `src/travel_agent/cli.py`, `src/travel_agent/api.py`, `src/travel_agent/agent/graph.py`, `web/src/screens/Guides.tsx`, `web/src/api.ts`
- Test: `tests/ingest/test_pipeline.py`, `tests/test_api.py`, `tests/agent/test_graph.py`, `web/src/screens.test.tsx`

**Interfaces:**
- Produces: `basic_countries(pages: Iterable[RawPage], full: Collection[str]) -> list[str]`: titles with a Wikivoyage country template that are not in the full list; `tra ingest basic`, which stores each one's country guide only, and its facts; `GET /api/guides/{title}` for such a country returns `{"basic": true, "place", "parts", "evidence"}` from `gather`, with no AI call.

- [ ] **Step 1: Write the failing tests:**
  - `test_basic_takes_the_country_page_only`: "Peru" is stored, "Cusco" is not, and "Japan" is not basic.
  - `test_a_basic_country_shows_its_source_sections`: the API returns the sections and facts, no plans, and the writer is never called. "Write it now" is refused.
  - `test_old_entry_rules_are_not_shown_for_a_basic_country`: visa text in "Get in" is left out and counted, as in full guides.
  - `test_an_answer_about_a_basic_country_says_so`: the answer has the warning "Basic coverage: only the country guide and key facts are stored for Peru."
  - Web: `a basic country shows its label, sections and facts, and no day plans`.
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3: Implement.** The page calls them "countries and territories", as Wikivoyage's list includes both.
- [ ] **Step 4:** Run both suites, load the 191 pages and rebuild the index. Open Peru and Iceland in the browser at 1280 and 375 pixels.
- [ ] **Step 5: Commit** `feat: basic coverage for every other country`.

### Task 6: Write the guides, try every country, and report

**Files:**
- Create: `evals/country_checks.yaml`, `docs/reports/phase-6-all-countries.md`
- Modify: `README.md`, `Progress.md`, `Task.md`, `Design.md`

- [ ] **Step 1:** Run `tra write-guides` once a day until the chosen guides are done. Update Progress.md after each run.
- [ ] **Step 2:** Read one guide per new country (27) against its evidence. Record claims read, wrong and loosely worded. A wrong claim gets a test and a fix before the next run.
- [ ] **Step 3:** Write 27 questions, one per new country, with answers checked in the source: 9 about places, 9 comparing two countries, 9 about entry rules. Entry answers have never been scored. The owner reviews them before the run.
- [ ] **Step 4:** Answer them once with the agent (about 110 Gemini requests, 40 Groq requests and up to 60 searches) and read every answer. They check the new data. They are not part of Phase 7's score.
- [ ] **Step 5:** Fresh review of the whole phase on the most capable model, then one fix pass.
- [ ] **Step 6:** Write the report with every problem found, and commit `docs: report all countries`.

## Order and waiting

Tasks 1 to 5 are building work and do not wait for quotas, except one scored run in Task 2. The waiting is in the background: climate for the first 81 places (about 3 days), then guides (about 8 to 10 days with choice A). The computer must be on for these runs. Phase 5's last guides use the same Groq allowance and go first.

## Known limits

- "Check latest" will often have no answer. Many official pages have no date, and pages in other languages may have dates the code cannot read. It then says so.
- Entry questions about basic-coverage countries will usually be declined, because no official sites are listed for them.
- Puerto Rico, Réunion and similar territories are not covered, because Wikivoyage does not list them under the 30 countries.

## Not in this phase

- "Personalise", if the owner agrees to Version 2.
- The final test on the 80 held-back questions (Phase 7).
- The website's final look, the public demo and photos.
