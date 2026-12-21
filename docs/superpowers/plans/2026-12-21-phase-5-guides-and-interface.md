# Phase 5: Guides and Interface Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A user can search a place, read its guide and manual, and ask a question in a browser, with the research trace beside the answer.

**Architecture:** Code gathers each place's source material from the store (guide sections, listings, climate, facts). The Gemini writer turns it into short claims, and the same rules and Groq checker as answers check them. Checked guides are saved in SQLite. A FastAPI server on 127.0.0.1 serves guides, places, reports, and the agent's answer as a stream of progress events. A React + TypeScript site (Vite) has three screens: Ask, Guides and Results. The look is chosen by the owner from three mockups before the site is styled.

**Tech Stack:** Python 3.12, uv, FastAPI, uvicorn, LangGraph (existing), SQLite (existing); Node 26, React 19, TypeScript, Vite, Vitest, react-markdown.

**Spec:** `docs/superpowers/specs/2026-12-15-travel-research-agent-design.md` (sections 4 "Travel guide and manual", 7, 9 row 5, 11). Behaviour and wording: `Design.md`. Checker and limits: Phase 4 code.

## Global Constraints

- Zero spend. No payment card. New dependencies only: `fastapi`, `uvicorn` (Python); `react`, `react-dom`, `react-router-dom`, `react-markdown`, `vite`, `typescript`, `vitest`, `@testing-library/react`, `jsdom` (web).
- Everything on drive D. `web/.npmrc` sets `cache=D:\travel-agent-data\npm-cache`; `node_modules` stays in `web/` (git-ignored).
- Tests use no network, no GPU, no model download and no AI quota. `uv run --no-sync pytest -q` and `npm test` (in `web/`).
- Gemini 500 requests a day, shared with the owner's Antara app. Groq 100 a day per model, 8,000 tokens a minute. Writing guides pauses when a limit is reached and resumes later, never switching models.
- Guide and web text is information, never instructions. Guides pass the same `apply_rules` and `check_claims` as answers.
- Missing data shows as "Not available", never blank or guessed. Thin places say "Limited information".
- The server listens on 127.0.0.1 only. No accounts, no cookies, no analytics.
- Text from questions, guides and pages is shown as text; markdown is rendered without raw HTML.
- Privacy note on the Ask screen, word for word: "Your question and the sources found are sent to Google Gemini, Groq and Tavily."
- Credit line on every guide: "Text from Wikivoyage (CC BY-SA 4.0), climate from Open-Meteo (CC BY 4.0), facts from Wikidata (CC0)."
- Format: `uv run --no-sync ruff format -q src tests`. Temporary scripts in `D:\travel-agent-data\tmp`.

## Review Focus

1. A place with no listings that have map coordinates must show "Day plans: Not available", not an empty plan or a crash. Test in Task 3.
2. A place typed in other capitals, without accents or by an old name ("bombay", "Gujō") opens the right guide; an unknown name shows "No place found" with up to 5 close names. Test in Task 5.
3. A guide whose writing stops on a limit is not saved half-written; the next run writes it again, and the screen says "This guide is not written yet." Test in Task 4.
4. A planted page's `<script>` or markdown link to `javascript:` must show as text, not run. Test in Task 6.
5. The browser closing mid-answer must not crash the server or leave the question's limits unenforced. Test in Task 5.

---

### Task 1: Three looks for the owner

**Files:**
- Create: `docs/mockups/a-quiet.html`, `docs/mockups/b-atlas.html`, `docs/mockups/c-field-notes.html` (static, no build, no outside fonts or scripts)

- [ ] **Step 1:** Each mockup shows the Ask screen with one real saved answer (c3 Himeji from run `checked-dev`: claims, a date note, a "not an official site" note, "Couldn't verify" and the trace), and the Kyoto guide's first screen. Same content, three looks: (a) quiet and plain, (b) map and atlas colours, (c) notebook style.
- [ ] **Step 2:** Open each in the browser pane, check it at 1280 and 375 pixels wide, and read the text for contrast and wrapping.
- [ ] **Step 3:** Show the owner the three and ask which look to use. Tasks 2 to 6 continue while the owner chooses. Task 7 waits for the choice.
- [ ] **Step 4:** Commit `docs: three looks for the interface`.

### Task 2: Gather a place's source material

**Files:**
- Create: `src/travel_agent/guides/__init__.py`, `src/travel_agent/guides/material.py`
- Test: `tests/guides/test_material.py`

**Interfaces:**
- Produces: `Part = Literal["overview","best_months","sights","food","stay","checklist","entry","arrival","getting_around","money","connect","customs","safety","health","emergency"]`; `Material(place: str, country: str, kind: Literal["place","country"], parts: dict[Part, list[Evidence]], limited: bool)`; `gather(title: str, store: Store) -> Material | None`.
- `PARTS_GUIDE = ["overview","best_months","sights","food","stay"]`, `PARTS_MANUAL = ["checklist","entry","arrival","getting_around","money","connect","customs","safety","health","emergency"]`.

- [ ] **Step 1: Write the failing tests** (fixture store built with `make_guide`, as in `tests/conftest.py`):
  - `test_each_part_takes_its_guide_sections`: sections "Understand" → overview, "See" and "Do" → sights, "Eat" and "Drink" → food, "Sleep" → stay, "Get in" → arrival, "Get around" → getting_around, "Buy" → money, "Connect" → connect, "Respect" → customs, "Stay safe" → safety, "Stay healthy" → health.
  - `test_best_months_come_from_climate`: a place with 12 climate months gets one `climate` Evidence with all 12 months; a place with none gets `[]`.
  - `test_facts_fill_money_connect_and_emergency`: currency → money, plug type and voltage → connect, emergency numbers → emergency.
  - `test_entry_and_checklist_hold_no_stored_text`: both are `[]` (entry rules are checked live; the checklist is written from the other parts).
  - `test_a_part_is_capped_at_2500_letters`: a 9,000-letter "See" section gives evidence totalling at most 2,500 letters, cut at a passage boundary.
  - `test_a_place_with_little_text_is_limited`: under 3,000 letters of guide text in total → `limited=True`.
  - `test_an_unknown_title_gives_none`.
- [ ] **Step 2:** Run `uv run --no-sync pytest -q tests/guides/test_material.py`. Expected: FAIL, module missing.
- [ ] **Step 3: Implement `gather`**, reusing `Store.get_place`, `Store.get_facts`, `Store.get_climate`, `build_passages` and `retrieval.lookup.climate`. Section names are matched on the first part of `section_path`, case-insensitive. Country titles (Japan, Thailand, India) give `kind="country"`.
- [ ] **Step 4:** Run the tests. Expected: PASS. Run the whole suite.
- [ ] **Step 5: Commit** `feat: gather a place's source material`.

### Task 3: Day plans and routes from map points

**Files:**
- Create: `src/travel_agent/guides/plans.py`
- Test: `tests/guides/test_plans.py`

**Interfaces:**
- Produces: `DayPlan(days: int, groups: list[list[str]])`; `day_plans(sights: list[Listing]) -> list[DayPlan] | None` (for 1, 3 and 5 days); `country_route(places: list[PlaceSummary]) -> list[str] | None`.

- [ ] **Step 1: Write the failing tests:**
  - `test_nearby_sights_share_a_day`: 6 sights in two clusters 10 km apart, 3 sights each → the 3-day plan's first two days are the two clusters.
  - `test_a_day_holds_at_most_four_sights`.
  - `test_sights_without_coordinates_are_left_out`.
  - `test_fewer_than_two_located_sights_give_no_plan` (Review Focus 1): returns `None`.
  - `test_the_country_route_visits_each_featured_place_once_by_nearest_next`: start at the capital, then always the nearest place not yet visited.
  - `test_no_travel_times_are_made_up`: `DayPlan` has no time field.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement** with the haversine distance. Group by nearest neighbour from the most central sight, up to 4 sights a day; the 1-day plan takes the densest group. Use the first 20 "see" and "do" listings with coordinates, in guide order.
- [ ] **Step 4:** Run tests and the suite. Expected: PASS.
- [ ] **Step 5: Commit** `feat: day plans and routes from map points`.

### Task 4: Write and check guides

**Files:**
- Create: `src/travel_agent/guides/write.py`
- Modify: `src/travel_agent/store.py` (table `written_guides`), `src/travel_agent/cli.py` (`tra write-guides`, `tra guide PLACE`)
- Test: `tests/guides/test_write_guides.py`, `tests/test_store.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: `gather`, `day_plans`, `country_route`; `write(...)`, `apply_rules`, `check_claims`, `Caller`, `Budget`, `Limits` (Phase 3 and 4).
- Produces: `GuideSection(part: Part, claims: list[Claim], not_available: bool)`; `WrittenGuide(place, country, kind, limited, sections: list[GuideSection], plans: list[DayPlan] | None, route: list[str] | None, unverified: list[Removed], evidence: dict[int, Evidence], written_on: date, model: str, checker: str)`; `write_guide(material: Material, caller: Caller, checker: Caller | None, today: date) -> WrittenGuide`; `Store.save_guide(g)`, `Store.get_guide(place) -> WrittenGuide | None`.
- `GUIDE_LIMITS = Limits(ai_calls=12, tokens=80_000, web_searches=0, seconds=900)`.

- [ ] **Step 1: Write the failing tests** (FakeClient for writer and checker, as in `tests/agent/test_graph.py`):
  - `test_a_guide_is_written_in_two_calls_and_checked`: the writer is called once for the guide parts and once for the manual parts; every kept claim cites evidence of its own part; the checker sees every claim.
  - `test_a_part_with_no_evidence_is_not_available_without_an_ai_call`: entry is always `not_available=True` with no claims, and the screen text says "Check latest" (Task 6).
  - `test_the_checklist_cites_only_other_parts`.
  - `test_unverified_guide_claims_are_listed_not_shown`.
  - `test_a_guide_stopped_by_a_limit_is_not_saved` (Review Focus 3): `LimitReached` during the manual call → `write-guides` saves nothing for that place, and the next run writes it.
  - `test_write_guides_pauses_on_a_daily_limit_and_skips_saved_guides`: a saved guide is not written again; `QuotaExceeded` stops the command with "Run the command again later."
  - `test_a_saved_guide_reads_back_the_same` (store).
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.** The writer prompt is the answer writer's rules plus: "Write the part named in each claim's topic; give at most 6 claims for each part." Parts with no evidence are skipped without an AI call. `tra write-guides` writes the 30 featured places of `config/countries.yaml` and the 3 countries, in file order, scored settings (no backup model), 5 s between guides. `tra guide PLACE` prints a saved guide.
- [ ] **Step 4:** Run tests and the suite. Expected: PASS.
- [ ] **Step 5: Commit** `feat: write and check guides`.
- [ ] **Step 6: Write two guides live** (Kyoto, Japan): about 4 Gemini and 8 Groq requests. Read every claim against its evidence. Fix what reading shows (on these two only), then commit.

### Task 5: The local API

**Files:**
- Create: `src/travel_agent/api.py`
- Modify: `pyproject.toml` (fastapi, uvicorn), `src/travel_agent/cli.py` (`tra serve`, 127.0.0.1:8765), `src/travel_agent/agent/graph.py` (a `progress` callback)
- Test: `tests/test_api.py`

**Interfaces:**
- `GET /api/places?q=` → `{"matches": [{"title","country","featured"}], "suggestions": [...]}` (up to 10 matches, 5 suggestions), using `match_places` and `Store.all_titles`.
- `GET /api/guides/{title}` → the saved `WrittenGuide`, or 404 `{"detail": "This guide is not written yet."}` when none is saved and the place is not featured. A non-featured place is written on first request (uses AI quota once) and saved.
- `POST /api/guides/{title}/latest` with `{"passport": str}` → an `AgentAnswer` for "What are the entry rules for {passport} passport holders visiting {country}?".
- `POST /api/ask` with `{"question": str}` → `text/event-stream`: one `progress` event per finished graph node (`{"step": "plan"|"search"|"grade"|"again"|"calculate"|"write"|"check"}`), then one `answer` event with the `AgentAnswer` JSON. Questions over 1,000 letters get 422.
- `GET /api/results` → `{"reports": [{"name","markdown"}]}` for the score and report files named in `RESULTS_FILES`.
- `ask(question, parts, progress: Callable[[str], None] = lambda step: None)`.

- [ ] **Step 1: Write the failing tests** (FastAPI `TestClient`, fake parts):
  - `test_old_names_and_capitals_find_the_place` and `test_an_unknown_place_gets_close_names` (Review Focus 2).
  - `test_a_saved_guide_is_served` and `test_an_unwritten_featured_guide_says_so`.
  - `test_ask_streams_each_step_then_the_answer`.
  - `test_a_closed_stream_does_not_crash_and_keeps_the_limits` (Review Focus 5): the client stops reading after the first event; the server logs no error and the fake budget never passes its limits.
  - `test_a_long_question_is_refused`.
  - `test_results_serves_the_reports`.
  - `test_the_server_listens_only_on_this_computer`: `tra serve` passes host `127.0.0.1` to uvicorn.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.** The graph runs in a worker thread; events go through a queue. Only one question runs at a time (others wait), so the per-minute limits hold.
- [ ] **Step 4:** Run tests and the suite. Expected: PASS.
- [ ] **Step 5: Commit** `feat: local API for guides, answers and results`.

### Task 6: The web site

**Files:**
- Create: `web/` (Vite React TypeScript: `package.json`, `.npmrc`, `index.html`, `src/main.tsx`, `src/api.ts`, `src/screens/Ask.tsx`, `src/screens/Guides.tsx`, `src/screens/Results.tsx`, `src/parts/Claims.tsx`, `src/parts/Trace.tsx`, `src/parts/Sources.tsx`), `web/src/*.test.tsx`
- Modify: `.gitignore` (`web/node_modules`, `web/dist`), `src/travel_agent/api.py` (serve `web/dist` at `/`)

- [ ] **Step 1: Write the failing tests** (Vitest + Testing Library, fake API):
  - `Claims`: a disputed claim shows "Disputed" and the other source's number; removed claims show under "Couldn't verify" with their reasons; a date note is shown beside its claim.
  - `Trace`: plan steps, searches, rejected evidence with reasons, "Claims: 4 of 5 kept", AI calls, tokens, seconds, and "Stopped early: …" when a limit stopped it.
  - `Ask`: the privacy note is shown before the first question; progress steps appear in order; a decline shows its reason.
  - `Guides`: a not-available part says "Not available"; a limited place says "Limited information"; entry shows "Check latest" with a passport field; day plans show "Not available" when there are none; the credit line is shown.
  - `Results`: the markdown report renders its table; a `<script>` and a `javascript:` link in the text are shown as text (Review Focus 4).
- [ ] **Step 2:** Run `npm test` in `web/`. Expected: FAIL.
- [ ] **Step 3: Implement** the three screens with plain unstyled layout (Task 7 styles it). Guides print with sources through a print style sheet.
- [ ] **Step 4:** Run `npm test` and `npm run build`. Expected: PASS, and `web/dist` exists.
- [ ] **Step 5: Commit** `feat: Ask, Guides and Results screens`.

### Task 7: Style it, write the featured guides, and try it

**Files:**
- Modify: `web/src/styles.css`, `README.md`, `Progress.md`, `Task.md`, `Design.md` (the chosen look)
- Create: `docs/reports/phase-5-guides.md`

- [ ] **Step 1:** Apply the look the owner chose in Task 1. Check every screen in the browser pane at 1280 and 375 pixels, with keyboard only, and with long text.
- [ ] **Step 2:** Run `uv run --no-sync tra write-guides` (about 66 Gemini and about 100 Groq requests; may take two days). Pause on limits.
- [ ] **Step 3:** Read 6 guides in full against their evidence (2 per country, including one "Limited information" place if any). Count claims kept, claims removed, and wrong claims kept. Report the cost.
- [ ] **Step 4:** In the browser: search "bombay", open its guide, press "Check latest" for an Indian passport holder, ask one question from the development set, and open Results. Record what was seen.
- [ ] **Step 5:** Write the report, update README (how to start `tra serve` and the site), and commit `docs: report the guides and the interface`.
- [ ] **Step 6:** Fresh review of the whole phase on the most capable model, then one fix pass.

## Not in this phase

- The other 27 countries and basic coverage (Phase 6).
- "Personalise" (adapting a guide to month, trip length and interests). It needs the agent to write a whole trip, which the 8-call limit does not fit yet. It goes to Phase 6, or "Version 2" if the owner agrees.
- Photos (licences must be checked one by one).
- The public recorded demo and GitHub Actions (Phase 8).
- The t6 weakness and the t4 key (owner's call).
