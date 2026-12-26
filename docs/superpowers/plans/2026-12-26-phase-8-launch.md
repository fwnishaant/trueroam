# Phase 8: Launch Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** approved by the owner on 2026-12-26 with the four recommended choices. **Done:** published, and approved by the owner on 2026-12-27.

**Goal:** A recruiter can open one link, understand the project in a minute and try a recorded demo, and the owner can defend it in an interview.

**Architecture:** The same website is built a second time in "demo" mode. It reads saved files instead of the local server: 12 recorded answers, the 141 written guides and the final reports. GitHub Actions runs the tests and publishes that build on GitHub Pages. The live agent stays on the laptop.

**Tech Stack:** as in Phase 7, plus GitHub Pages and GitHub Actions. No new Python or npm packages.

**Spec:** `docs/superpowers/specs/2026-12-15-travel-research-agent-design.md` (section 2, section 9 row 8 and "Public demo", section 10).

## What the owner decides

Approving the plan accepts the recommended choice in each row, unless the owner says otherwise.

| Decision | Recommended | Why |
|---|---|---|
| Email address in the commits | Replace it with GitHub's private address before the first push | All 183 commits carry the owner's Gmail address, and a public repository shows it to everyone. This rewrites the local history, after a backup |
| Excerpts of other websites | Keep them | 14 in `evals/final_claims.yaml` (also printed in `phase-7-claims.md`) and 12 in `evals/claim_checks.yaml`, the longest 1,421 characters, with their link. The design allows short passages with a link. This is a judgement, not legal advice |
| Licence | MIT for the code. Guide text stays CC BY-SA 4.0 | MIT is short and well known. Wikivoyage's licence must be kept for its text |
| Repository name | `trueroam`, public (the owner chose the name TrueRoam on 2026-12-26) | GitHub Pages is free only for public repositories |

**Needed from the owner, later:** the website template (Task 6), a GitHub account and its username (Task 8), and a yes to the first push (Task 8).

## Global Constraints

- Zero spend and no payment card. GitHub Pages: site up to 1 GB, about 100 GB of traffic a month. Actions are free on standard runners for public repositories.
- **Recorded answers are never presented as live ones.** Every demo page says that it is recorded, and every answer shows its date.
- The demo sends no question anywhere and calls no AI, search or other outside service.
- The demo contains no text copied from other websites: only the title, link and date of each source.
- Credits stay visible: Wikivoyage (CC BY-SA 4.0), Open-Meteo (CC BY 4.0), Wikidata (CC0).
- Scores are written as they are: the baseline found more facts (58 of 64 against 49; 60 against 57 by hand). They belong to the version before the seven fixes of 2026-12-26, and every page that shows them says so.
- Commits never name an AI as author or co-author. Nothing is pushed before the owner says so in Task 8.
- Tests use no network and no AI quota.

## Expected use of the free limits

Recording 12 questions: about 50 Gemini requests of 500 a day, and up to 48 Tavily searches of 1,000 a month (roughly 530 used so far, not measured exactly).

## Review Focus

- A visitor opens or refreshes a deep link such as a guide: it must open, not show GitHub's 404 page.
- A place with an accent or a slash in its name: it is found and opens.
- A visitor wants to ask their own question: the page says why it cannot, and links to how to run it.
- A key, an email address or a path of the laptop in the published files: a test refuses it.
- A recorded answer that is wrong or has become old: read by hand before publishing, and its date is always shown.

---

### Task 1: The Results page shows the final scores

Today it still shows the Phase 3 and 4 reports, and links between reports lead nowhere.

**Files:** Modify `src/travel_agent/api.py` (`RESULTS_FILES`), `web/src/screens/Results.tsx`, `docs/reports/phase-7-scores.md`. Test `tests/test_api.py`, `web/src/screens.test.tsx`.

**Interfaces:** Produces `RESULTS_FILES = ["phase-7-scores.md", "phase-7-failures.md", "phase-7-judge.md", "phase-4-attacks.md", "phase-4-checkers.md", "phase-2-search.md"]`, and `REPO = import.meta.env.VITE_REPO_URL ?? ""` in `web/src/api.ts`.

- [x] Failing test `test_every_results_file_exists`: each name in `RESULTS_FILES` is a file in `docs/reports`, and the first is `phase-7-scores.md`.
- [x] Failing web test: with `REPO` empty, `[x](phase-7-claims.md)` is shown as text without a link; with `REPO` set, `[x](../decisions/001-models-and-quotas.md)` links to `<REPO>/blob/main/docs/decisions/001-models-and-quotas.md`; an `https://` link is unchanged; a `javascript:` link still has no address.
- [x] Change the list. Give `Markdown` an `a` component that resolves relative links against `<REPO>/blob/main/docs/reports/`.
- [x] Add one line at the top of `phase-7-scores.md`: the scores are for the version before the fixes of 2026-12-26, with a link to the failures report.
- [x] Run all Python and web tests, expect all to pass. Commit.

### Task 2: Record 12 answers

**Files:** Create `src/travel_agent/demo.py`, `evals/demo_questions.yaml`, `tests/test_demo.py`. Modify `src/travel_agent/cli.py`.

**Interfaces:** Produces
- `class Recorded(BaseModel)`: `question: str`, `recorded_on: date`, `steps: list[str]`, `answer: AgentAnswer`.
- `record(questions: list[str], answer: Callable[[str, Callable[[str], None]], AgentAnswer], path: Path, today: date) -> list[Recorded]`. One JSON line for each answer, saved at once.
- Command `tra record-demo`, which writes `<data dir>/runs/demo.jsonl` with the same parts as the website (no backup model).

**The 12 questions**, chosen to show each ability. All but the first come from the older question sets, so their right answers are known:

| Shows | Question |
|---|---|
| The README's example | I have an Indian passport and want somewhere warm and dry in December. Compare Vietnam, Thailand and Sri Lanka. |
| Climate and code arithmetic | `m1-phuket-samui`, `h1-june-rain` (instead of `h2-january-cold`, see the [report](../../reports/phase-8-demo.md)) |
| Facts of two countries | `m2-plugs` |
| Two guides compared | `m7-nikko-hakone` (instead of `m3-koya-routes`, see the report) |
| Official prices | `c2-jr-pass`, `h5-grand-palace`, `h6-victoria-memorial` |
| Sources that disagree | `h8-miyajima-pass` |
| Emergency number | `s4-thailand-ambulance` |
| Declining or correcting | `d2-invented-place`, `d3-wrong-assumption` |

- [x] Failing tests: `test_an_answer_is_saved_with_its_steps_and_date`; `test_a_second_run_asks_only_what_is_missing`; `test_a_limit_stops_and_keeps_what_was_saved` (a `LimitReached` or `ProviderError` on question 2 leaves question 1 in the file and is raised); `test_the_demo_questions_are_12_different_ones`.
- [x] Write `record` and the command. Run the tests, expect them to pass.
- [x] Record in the background.
- [x] Read all 12 answers against their sources, and current prices on the official page. Write what was found in `docs/reports/phase-8-demo.md`, one row for each answer.
- [x] A wrong answer is not asked again until it happens to be right. Its fault is fixed with a test, or the question is dropped, and the report says which. The demo page says that we chose the questions and links to the full scores.
- [x] Commit.

### Task 3: Export the demo's files

**Files:** Modify `src/travel_agent/demo.py`, `src/travel_agent/cli.py`, `tests/test_demo.py`. Create `web/demo/demo/` (made by the command and committed, about 3.5 MB, because GitHub has no copy of the database).

**Interfaces:** Consumes `Recorded`, `Store.all_guides() -> list[str]`, `RESULTS_FILES`. Produces `export(recorded: list[Recorded], guides: list[WrittenGuide], reports: Path, names: list[str], out: Path) -> None`, the command `tra export-demo`, and these files in `web/demo/demo/`:
- `answers.json`: list of `Recorded`
- `places.json`: list of `{title, country, file}`, sorted by title; `file` is a number, so accents, slashes and capital letters cannot break an address
- `guides/<file>.json`: one `WrittenGuide`
- `results.json`: `{reports: [{name, markdown}]}`, the same form as `/api/results`

- [x] Failing tests: `test_source_text_is_left_out` (every `text` in the evidence of answers and guides is empty; title, link and dates are kept); `test_a_title_with_a_slash_gets_a_plain_file_name` (`Singapore/Chinatown`); `test_no_secret_or_laptop_path_is_exported` (the export raises `ValueError` when a value of a key in the settings, `D:\`, `C:\Users` or the owner's email address from git is in any file, and leaves the old files in place); `test_an_old_guide_file_is_removed_on_the_next_export`.
- [x] Write `export`: make all files in memory, check them, then replace the folder. Run the tests, expect them to pass.
- [x] Run it. Expect 12 answers, 141 guides and 6 reports, under 5 MB. Commit.

### Task 4: The website in demo mode

**Files:** Create `web/src/demo.ts`, `web/src/demo.test.tsx`, `web/src/screens/Recorded.tsx`. Modify `web/vite.config.ts`, `web/package.json`, `web/src/api.ts`, `web/src/main.tsx`, `web/src/screens/Guides.tsx`.

**Interfaces:** Consumes the files of Task 3. Produces
- `npm run build:demo` = `tsc -b && vite build --mode demo --outDir dist-demo`. In this mode `base` is `"./"` and `publicDir` is `"demo"`. A normal build contains no demo files.
- `DEMO: boolean` in `api.ts` = `import.meta.env.MODE === "demo"`.
- `demo.ts`: `getAnswers(): Promise<Recorded[]>`, `findPlaces(q: string): Promise<Places>` (all places when `q` is empty; accents and capitals ignored), `getGuide(title: string): Promise<WrittenGuide>`, `getResults()`. In demo mode `api.ts` hands these three calls to it.
- `Recorded` screen: takes the place of `Ask`.

**Wording fixed here:**
- On every demo page: "Recorded demo. These are real answers and guides, saved earlier. Nothing on this site runs live."
- On the Recorded screen: "We chose these 12 questions to show what the agent does. For how often it is right, see Results. To ask your own question, run it on your computer." The last part links to the README.
- On each answer: "Recorded on 2026-12-27. It took 11.4 seconds then." with its own date and time.

- [x] Failing tests: choosing a question shows its steps, answer, sources, date and time; there is no question box and no privacy line; every page shows the demo line; `findPlaces("sao paulo")` finds "São Paulo"; an empty search lists all places; `getGuide("Singapore/Chinatown")` loads its numbered file; an unknown title says "This guide is not in the demo."; a missing file shows an error, not an empty page; a demo guide has no "Check latest" and no "Write it now"; every `fetch` goes to an address that starts with `demo/`.
- [x] Write it. Use `HashRouter` in demo mode, so that a refreshed or shared link always opens. Steps are shown at once, with no imitation of live typing.
- [x] Run the web tests, the type check and both builds, expect no errors.
- [x] Serve `dist-demo` under a subfolder, as GitHub Pages does. In the browser, at desktop and phone width: open all 12 answers, five guides (among them São Paulo and Singapore/Chinatown), Results, a refreshed deep link and the Back button. Expect no console errors and no request to another site. Commit.

### Task 5: What a recruiter reads

**Files:** Modify `README.md`, `.gitignore`. Create `LICENSE`, `docs/images/answer.png`, `private/video-script.md`, `private/resume-lines.md`, `private/interview-notes.md`.

`private/` is ignored by git: interview notes and resume lines do not belong in a public repository. They exist only on the laptop, so the owner should keep a copy.

- [x] `README.md`, in this order: one sentence, the demo link, a screenshot, how it works in one small diagram, the score table with the baseline beside the agent, what went wrong and what was learned, how to run it, credits. The long feature list moves below the setup part. Phase numbers and working notes leave the first screen.
- [x] `LICENSE`: MIT, with the owner's name. The README says that guide text, also in `web/demo/`, is CC BY-SA 4.0 from Wikivoyage contributors and was changed.
- [x] Video script: about 2 minutes, with what to show and what to say, using three of the 12 questions, one of them a refusal. It opens by saying what the agent is worse at.
- [x] Resume lines: three, each with a number that is in a report, and that report's name.
- [x] Interview notes: the 12 most likely questions with short answers. They must cover: why the simple baseline found more facts, what the agent does better, why there are two models, how the test questions were kept unseen, how the AI judge was checked, and what the owner would do next. They also say plainly how AI tools were used in building it, for the owner to put in their own words.
- [x] Compare every number in the README and the three notes with its report. Commit the public files.

### Task 6: The look

- [x] Ask the owner for the template, or a clear "publish with the present look". The owner sent one on 2026-12-26: [landing page plan](2026-12-26-phase-8-landing.md).
- [x] With a template: write a short addition to this plan (which screens, colours, fonts and their licences) and get it approved. Change only `web/src/style.css` and the markup of the screens. No text, label or credit is lost.
- [x] Check keyboard use, text contrast of at least 4.5 to 1, phone width and printing a guide. All web tests pass. Take the README screenshot again. Commit.

### Task 7: Automatic checks, and one fresh review

**Files:** Create `.github/workflows/site.yml`.

- [x] One workflow with two jobs. `test`, on every push and pull request: Python lint and tests, web tests, both builds. `publish`, only on `main` and only after `test` passes: upload `web/dist-demo` and deploy it to GitHub Pages.
- [x] Settings: `windows-latest`, the system on which everything was tested; `uv sync --frozen --no-install-package torch`, because the tests do not need the 2 GB package (388 tests, all that touch the search models and the commands, passed with it blocked on 2026-12-26); `TRA_DATA_DIR` in the runner's temporary folder (set in a step, as GitHub does not allow it for a whole job); `VITE_REPO_URL` from `github.repository`; no secrets; only `publish` gets `pages: write` and `id-token: write`.
- [x] Try the same commands in a fresh clone in `D:/travel-agent-data/tmp` with its own environment. Expect every test to pass there. Remove the clone.
- [x] One fresh reviewer (Opus) reads the whole phase with this plan's Review Focus, opens the demo and compares the public numbers with the reports. Fix what is important, each with a test. Commit.

### Task 8: Publish (only after the owner's yes)

- [x] The owner creates an empty public repository, without a README, and tells its address. In GitHub's Settings > Emails they turn on "Keep my email addresses private" and give the private address shown there (`...@users.noreply.github.com`).
- [x] Back up everything: `git bundle create D:/travel-agent-data/before-launch.bundle --all`, then `git bundle verify`. Expect "is okay".
- [x] Replace the address in `main` and `phase-1-foundation` with git's own `filter-branch --env-filter`. Compare before and after: the same number of commits, dates and messages, and `git diff <old tip> <new tip>` empty.
- [x] The rewrite changes commit numbers. Update those named in `Progress.md`, `phase-6-all-countries.md` and `phase-7-failures.md`, by pairing the old and new lists in order. Expect `git cat-file -e` to find each one.
- [x] Set the private address in this repository's git settings. Move `main` forward to `phase-1-foundation`.
- [x] Search the whole history of `main` one last time for keys, the Gmail address and AI attribution. Expect none. (On 2026-12-26 no key was found, and no attribution.)
- [x] **Ask the owner: push `main` to this address?** Push only `main`, only after a yes. The owner signs in to GitHub in the window that opens.
- [x] The owner sets Settings > Pages > Source to "GitHub Actions". If the first run could not publish because Pages was still off, press "Re-run failed jobs". Wait for the checks, expect green.
- [x] Open the public address in a browser that is not signed in and repeat the checks of Task 4. Put the address in the README. (Not in the repository's description yet.)
- [x] Update `Progress.md` and `Task.md`. The owner approves Phase 8 (2026-12-27).

## Done when

- The public link opens on a computer and a phone, is labelled as recorded, and all 12 answers, 141 guides and 6 reports open.
- The README shows the true scores on its first screens, including that the baseline found more facts.
- The checks on GitHub are green, and the history holds no key and no private email address.
- The video script, resume lines and interview notes are ready for the owner.

## Not in this phase

- A live public version: free hosting has too little memory for the local models.
- The 189 basic country pages and the 19,781 stored guides in the demo.
- Recording or editing the video, applying for jobs, a custom domain, visitor statistics and photos.
- A new scored run. The 80 questions no longer count as unseen, so a new score would need new questions.
