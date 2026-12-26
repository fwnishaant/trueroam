# TrueRoam

**Travel answers that show their sources.** TrueRoam is an AI research agent that answers hard travel questions: it plans the research, searches guides, data and official sites, checks every claim with a second AI model, and shows its sources.

**Demo:** the link is added here when the site is published. The demo replays 12 recorded answers and 141 written guides. Nothing in it runs live.

![The first page: country photos in an arc below the question box](docs/images/landing.png)

![An answer about a day pass in Hiroshima: two claims with their dates, a closed list of what could not be verified, and the sources](docs/images/answer.png)

## How it works

```mermaid
flowchart LR
  Q[Question] --> P[Plan] --> S[Search]
  S --> G[Grade the evidence]
  G -- something is missing --> S
  G --> C[Calculate in code] --> W[Write] --> V[A second model checks each claim] --> A[Answer with sources]
  S -.- D[(19,781 travel guides, country facts, ten years of weather, web search)]
```

- **Numbers come from a source, or from code.** The AI does not do the arithmetic.
- **A claim that cannot be verified is taken out,** and listed with the reason.
- **Entry rules are shown only from an official page with a recent date.** Without one, the answer says that it could not confirm them, and to ask the embassy.
- **It costs nothing to run.** Search runs on a laptop, and the AI models are on free plans with small daily limits.

Built with Python, LangGraph, LanceDB, SQLite, FastAPI, React, Gemini Flash-Lite (writer) and gpt-oss-120b (checker).

## Is it any good?

It was tested once on 80 questions that nothing was tuned on, beside a simple baseline: one search, the same writer model, the same guides and no checking. **The baseline found more facts than the agent.**

| | Agent | Simple baseline |
|---|---|---|
| All expected facts, scored by code | 49 of 64 | **58 of 64** |
| All expected facts, read by hand | 57 of 64 | **60 of 64** |
| Current facts that cite an official site | **10 of 12** | 3 of 12 |
| Declines what it should not answer | **16 of 16** | 14 of 16 |
| Middle time for an answer | 11.4 s | **5.6 s** |

The baseline explained its refusals better, and one of its two misses can be defended. What counts as an official site comes from this project's own list, which the agent also searches with.

Of 60 sampled claims from its guides and answers, 59 were supported by their source. Two AI models judged them, and the project's owner also marked 30 of them. The judges can miss subtle errors: on a harder set, the better one caught only 4 of 16.

**What was learned:**
- For questions with one clear fact, planning and checking add time and new ways to fail. They lost more right facts than they saved.
- The agent's gain is in the sources: it goes to the official site, and it shows what it could not verify.
- Reading every answer found seven real faults, in every stage from the plan to the checker. One example: code did not read "6.30pm" as a time, so a right opening hour was removed. All seven were fixed after the test. **The scores above are from before those fixes.** The 80 questions no longer count as unseen, so they were not scored again.
- The checker is not perfect. On 40 known claims it kept 2 of the 16 wrong ones.

Read more: [all scores](docs/reports/phase-7-scores.md), [what went wrong](docs/reports/phase-7-failures.md), [how claims were judged](docs/reports/phase-7-judge.md), [attacks with planted web pages](docs/reports/phase-4-attacks.md), [the demo's answers, checked](docs/reports/phase-8-demo.md).

## Set up (Windows PowerShell)

Needs [uv](https://docs.astral.sh/uv/). The scripts keep everything on drive D. Change `TRA_DATA_DIR` in `.env` and the path in `scripts/env.ps1` to use another place.

```powershell
Set-ExecutionPolicy -Scope Process RemoteSigned -Force
. .\scripts\env.ps1
uv sync
Copy-Item .env.example .env
uv run tra download
uv run tra ingest guides
uv run tra ingest facts
uv run tra ingest basic
uv run tra ingest climate
uv run tra index
```

Run the first two lines in every new terminal, from the project folder. The first lets local scripts run in that window only.

The climate step stops at a free service's daily limit, after about 35 places (about 4 minutes each). Run it once a day until it says that all places are done.

### The website

Needs [Node.js](https://nodejs.org/). `web/.npmrc` keeps npm's downloads on drive D: change its path if you have no such drive. Build the pages once, then start the local server:

```powershell
cd web; npm install; npm run build; cd ..
uv run tra write-guides
uv run tra serve
```

Open http://127.0.0.1:8765. The server listens on this computer only. `tra write-guides` writes the 141 featured guides. It uses Gemini and Groq quota, and waits when a limit is reached. `--gemini-checker` is much faster, because Groq's daily limit allows only about 11 to 14 guides a day for each of its checkers. It can be run again: it skips guides already written. Other places are written the first time they are opened.

Search downloads about 2.4 GB of local models the first time, plus about 3 GB of Python packages. It was tested on an NVIDIA GPU with 6 GB of memory, where it used about 2 GB.

## Commands

| Command | What it does |
|---|---|
| `uv run tra show Kyoto` | Everything stored about a place |
| `uv run tra download --refresh` | Gets newer Wikivoyage files, if there are any |
| `uv run tra search "night train to Chiang Mai"` | Searches the stored guides |
| `uv run tra ask "Is Jaipur hotter than Udaipur in May?"` | An answer from the research agent. Add `--trace` to see how it was made |
| `uv run tra ask-baseline "Is Jaipur hotter than Udaipur in May?"` | A simple AI answer with sources |
| `uv run tra serve` | Starts the website at http://127.0.0.1:8765 (Ask, Guides, Results) |
| `uv run tra write-guides` | Writes and checks the featured guides. Uses free AI quota. Run it again with `--second-checker` in another window to go about twice as fast: a second Groq model with its own limit starts from the other end |
| `uv run tra guide Kyoto` | Prints a written guide with its sources |
| `uv run tra index` | Rebuilds the search index after guides are reloaded |
| `uv run tra eval-search` | Scores search on the development questions |
| `uv run tra eval-baseline` | Scores the simple AI answers. Uses free AI and web quota |
| `uv run tra eval-agent --name 1` | Scores the agent on 28 questions, or the baseline with `--system baseline`. `--countries` runs the 27 country checks instead. Uses free AI and web quota |
| `uv run tra coverage` | Writes the coverage report |
| `uv run tra spot-check` | Writes 2 random values for each country to check |
| `uv run tra check-keys` | Tests the API keys in `.env` |
| `uv run tra compare-models` | Scores AI models on ten fixed cases |
| `uv run tra record-demo` | Asks the 12 questions of the demo and saves the answers. Uses free AI and web quota |
| `uv run tra export-demo` | Writes the demo's files. `npm run build:demo` in `web/` then builds the demo site |
| `uv run pytest` | Runs the tests, with no network or AI use |
| `npm test` (in `web/`) | Runs the website tests |

## Everything it has

- 19,781 Wikivoyage guides for 30 countries, with old names such as Bombay also working. 189 more countries and territories have basic coverage: their facts and their own guide page, always labelled
- A local website to ask questions, read guides and see the results, and a recorded demo of it
- Written guides in which every claim cites its source, and a second model checked every claim that the AI wrote. 141 are ready
- Current country facts, with emergency numbers checked against official pages
- A second model (Groq `gpt-oss-120b`) checks every claim; claims it cannot verify are removed and listed
- Medical, legal and emergency questions get a fixed message to seek official help
- Monthly climate from ten years of daily weather (2016 to 2025) for at least three places of each country. Other places get theirs when their guide is first opened
- Entry rules are shown only when their page has a date from the last six months. Many official pages have none, so most entry questions end with "check the official pages"
- A source link, version and date for stored guides, and a report of known gaps
- Local search over 540,955 passages. It found 13 of 13 expected passages in a small test
- A simple AI answer with sources, which the agent must beat
- A research agent that plans, searches official sites first, grades its evidence, calculates in code and cites every claim. On 3 tuning questions about current prices it always cited the official site, and the baseline never did. On 8 unseen hard questions, asked twice, it had every expected fact in 9 of 16 answers, against 11 of 16: [what worked and what did not](docs/reports/phase-3-agent.md)

[Checked agent](docs/reports/phase-4-agent.md) | [Agent and baseline scores](docs/reports/phase-3-scores.md) | [Search scores](docs/reports/phase-2-search.md) | [Baseline scores](docs/reports/phase-2-baseline.md) and [what reading them showed](docs/reports/phase-2-baseline-review.md) | [Models and limits](docs/decisions/001-models-and-quotas.md) | [Guides and website](docs/reports/phase-5-guides.md) | [Coverage report](docs/reports/phase-6-coverage.md) | [Spot check: 54 of 54 saved values match their source](docs/reports/phase-6-spot-check.md) | [Official sites](docs/reports/phase-6-sites.md)

**Privacy:** your question and the sources found are sent to Google Gemini, Groq, Cloudflare and Tavily.

## Project files

[Product](Product.md) | [Architecture](Architecture.md) | [Design](Design.md) | [Rules](Rules.md) | [Tasks](Task.md) | [Progress](Progress.md) | [Memory](Memory.md)

## Credits

- Travel guides: [Wikivoyage](https://en.wikivoyage.org/) contributors, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Text is cleaned and restructured.
- Weather: [Open-Meteo](https://open-meteo.com/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Averages are calculated from its daily data.
- Country facts: [Wikidata](https://www.wikidata.org/), CC0.
- Photos: 30 photographers on [Wikimedia Commons](https://commons.wikimedia.org/), each under its own free licence, cropped and made smaller. Names and licences are in [photos.json](web/src/photos.json) and under "Photo credits" on the site.
- Design: the first page follows the idea of [Scroll Morph Hero](https://21st.dev/@prashantsom75/components/scroll-morph-hero) by Prashant Som, and the other pages follow the pattern of the [Celer template](https://celer-ai-template.vercel.app/). The code is this project's own.
- Fonts: [Geist and Geist Mono](https://github.com/vercel/geist-font), and [Instrument Serif](https://github.com/Instrument/instrument-serif), SIL Open Font License 1.1.

## Licence

The code is under the [MIT licence](LICENSE). The travel guide text is not: it comes from Wikivoyage contributors, was changed, and stays under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). This includes the written guides in `web/demo/`, and guide excerpts in `evals/`, `tests/` and `docs/`. The photos in `web/src/photos/`, which are also in the pictures in `docs/images/`, stay under the licences in `photos.json`. Short excerpts of other websites belong to their owners.
