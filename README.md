# Travel Research Agent

Answers hard travel questions by planning the research, checking the evidence and citing every claim.

> "I have an Indian passport and want somewhere warm and dry in December. Compare Vietnam, Thailand and Sri Lanka."

**Status:** Phase 7 of 8 (final testing). On 80 questions that nothing was tuned on, the simple baseline found all expected facts in 58 of 64 answers and the agent in 49 (60 and 57 when read by hand). The agent's clearest advantage was citing official sites for current facts (10 of 12 against 3, by our own list of sites). It declined all 16 questions that it should not answer (the baseline 14), but did not explain what was wrong with them. It was about twice as slow. Of 60 sampled claims, 59 were supported by their source. See [the scores](docs/reports/phase-7-scores.md), [what went wrong](docs/reports/phase-7-failures.md) and [Progress.md](Progress.md).

## What works now

- 19,781 Wikivoyage guides for 30 countries, with old names such as Bombay also working. 189 more countries and territories have basic coverage: their facts and their own guide page, always labelled
- A local website to ask questions, read guides and see the results
- Written guides in which every claim cites its source, and a second model checked every claim that the AI wrote. 141 are ready
- Current country facts, with emergency numbers checked against official pages
- A second model (Groq `gpt-oss-120b`) checks every claim; claims it cannot verify are removed and listed
- Medical, legal and emergency questions get a fixed message to seek official help
- Monthly climate from ten years of daily weather (2016 to 2025) for the first three places of each country. Other places get theirs when their guide is first opened
- Entry rules are shown only when their page has a date from the last six months. Many official pages have none, so most entry questions end with "check the official pages"
- A source link, version and date for stored guides, and a report of known gaps
- Local search over 540,955 passages. It found 13 of 13 expected passages in a small test
- A simple AI answer with sources, which the agent must beat
- A research agent that plans, searches official sites first, grades its evidence, calculates in code and cites every claim. On 3 tuning questions about current prices it always cited the official site, and the baseline never did. On 8 unseen hard questions, asked twice, it had every expected fact in 9 of 16 answers, against 11 of 16: [what worked and what did not](docs/reports/phase-3-agent.md)

[Checked agent](docs/reports/phase-4-agent.md) | [Agent and baseline scores](docs/reports/phase-3-scores.md) | [Search scores](docs/reports/phase-2-search.md) | [Baseline scores](docs/reports/phase-2-baseline.md) and [what reading them showed](docs/reports/phase-2-baseline-review.md) | [Models and limits](docs/decisions/001-models-and-quotas.md) | [Guides and website](docs/reports/phase-5-guides.md) | [Coverage report](docs/reports/phase-6-coverage.md) | [Spot check: 54 of 54 saved values match their source](docs/reports/phase-6-spot-check.md) | [Official sites](docs/reports/phase-6-sites.md)

**Privacy:** your question and the sources found are sent to Google Gemini, Groq, Cloudflare and Tavily.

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

Needs [Node.js](https://nodejs.org/). Build the pages once, then start the local server:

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
| `uv run pytest` | Runs the tests, with no network or AI use |
| `npm test` (in `web/`) | Runs the website tests |

## Project files

[Product](Product.md) | [Architecture](Architecture.md) | [Design](Design.md) | [Rules](Rules.md) | [Tasks](Task.md) | [Progress](Progress.md) | [Memory](Memory.md)

## Credits

- Travel guides: [Wikivoyage](https://en.wikivoyage.org/) contributors, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Text is cleaned and restructured.
- Weather: [Open-Meteo](https://open-meteo.com/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Averages are calculated from its daily data.
- Country facts: [Wikidata](https://www.wikidata.org/), CC0.
