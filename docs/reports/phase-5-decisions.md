# Phase 5: decisions made while building

Each line gives the decision, why, and what it costs if it is wrong. They were made without asking the owner, so change any that look wrong.

- Pre-flight: Task 3 consumes Material.parts["sights"] (Evidence) but day_plans takes list[Listing] — day_plans reads listings from Store.get_place, not from Material — Evidence has no coordinates — none.
- Task 1: the mockups use m5 (Bangkok–Chiang Mai–Pai) instead of c3 — c3 has no "not an official site" note and no "Couldn't verify"; m5 has rejected evidence and non-official sites — labels and the "Couldn't verify" line are marked as examples in the banner, because run files saved no labels and no claim was removed — none.
- Task 1: the guide side shows layout only (overview from Kyoto's real Understand text, "Not available" day plans, Check latest) — no guide is written before Task 4 — none.
- Task 2: customs, safety and health come from the country guide when the place has none — Kyoto has no Respect, Stay safe or Stay healthy section, and the plan would have shown "Not available" for facts the Japan guide holds — a country's general advice can be less specific than a city's.
- Task 2: facts are added after the 2,500-letter cap (Japan's connect part is 2,577 letters) — facts are short and always wanted — none.
- the saved Phase 3b and 4 runs are not rerun after the reload — only 10 guides changed, none cited by a dev or test answer checked here — later runs use the fixed data, so old and new runs are not exactly the same setup.
- Task 3: country_route takes (start, [(title, lat, lon)]) instead of PlaceSummary — summaries have no coordinates — the caller picks the start (Task 4).
- Task 3: plans have as many days as there are groups (a 3-day request with 2 groups gives a 2-day plan; repeated plans are dropped) — never invent a day — fewer plans for small places.
- Task 3: sights come from the place and each district in turn (one level down), see and do only — the first 20 in guide order were all Arashiyama for Kyoto — Goa (a state whose towns are two levels down) gets no day plans, and Agra's days follow the fort's and Taj's separate buildings.
- Task 4: Store saves guides as JSON text (save_guide(place, json), get_guide -> str | None) — store must not import guides (guides import store) — none.
- Task 4: write_guide also takes plans and route (computed by the caller) — keeps write_guide free of the store — none.
- Task 4: a claim citing another part's evidence is removed ("It cites evidence from another part of the guide."); the checklist may cite any manual evidence; entry claims are never written — plan said claims cite their own part — none.
- Task 5: an unsaved featured guide gives 404 "This guide is not written yet."; an unsaved non-featured guide is written on first request and saved — the brief's sentence reads both ways; featured guides are written ahead by write-guides — a first visit to a small place spends up to 12 AI calls.
- Task 5: ApiParts takes answer(question, progress) and write(title) callables, not AgentParts — tests need no graph or index; tra serve wires the real ones (scored: no backup model) — none.
- Task 5: Store connects with check_same_thread=False — the server's question thread shares one Store, one question at a time (lock) — none while the lock holds.
- Task 5: write_place() in guides/write.py now holds the per-place writing, used by tra write-guides and the API — no copy of the logic — none.
- Task 5: tra guide prints "Day plans: Not available" for a place with no plans (Review Focus 1).
- Task 5: a failed question sends a "failed" event with the error text — the page must show something; the server keeps running — none.
- Task 4: the live step's 413 cause — Groq counts a request as prompt + the reply it may give (5,830 + 3,072 = 8,902 > 8,000); 40 claims made a 3,072-token cut-off reply. Fixed: the whole request is measured (not only evidence), at most 10 claims a request, Groq replies capped at 2,000 tokens (6,000 + 2,000 ≤ 8,000) — tests RED→GREEN — answer checks with more than 10 claims now take two requests.
- Task 6: added remark-gfm (not in the dependency list) — react-markdown alone cannot render the report tables the plan's test asks for — one more small package.
- Task 6: the planted-markdown test checks that no link points to javascript: and no <script> element exists; the word may still show as text — "shown as text" is the requirement.
- Task 6: the entry part shows "Not available" plus Check latest; a separate Answer part (claims, sources, trace) is shared by Ask and Check latest; web/dist is served by the API at / with page addresses opening index.html.
- Task 7: write-guides retries a place up to 3 times, 60 s apart, when the service is busy (503); a daily limit or refusal still stops at once — Gemini answered 503 on the first try of almost every place today — a long outage costs at most 3 minutes per run before it stops.
- Task 7: owner said "choose anything for now"; look A (Quiet) applied in web/src/style.css; the owner will give a template after the project is built.
- Task 7: guides drop entry-rule claims in every part (topic entry or visa words, not the Visa card) with "Entry rules change often, so they are shown only when you press Check latest." — Japan's guide had copied 6 visa rules from "Get in" into arrival and checklist — a guide loses some true transit and visa facts. Saved guides cleaned by a one-off script (backup travel-before-entry-clean.sqlite); a false match on "Visa or MasterCard" was put back.
- Final: I4b (a split check waits 60 s for Groq's minute, so an answer with more than 10 claims or large evidence is slower and can hit Phase 4's 120 s limit) is not changed — answers rarely pass 10 claims; the wait is guarded by the time limit — cost: such an answer is declined as not checked instead of answered.

## Small problems set aside in the review

All of these were fixed later, on the owner's request.

- a second question waits on the lock with no message, and a closed page's waiting question still runs.
- a slow search reply can replace a newer one (no cancel flag in Guides search).
- `tra guide bombay` uses exact titles, not match_places.
- progress, loading and errors are not all aria-live (role="status" added only on the guide page).
- route_for drops a place at latitude 0.
- removed claims are saved as Claim, so "Couldn't verify" loses their part.
