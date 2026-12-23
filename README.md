# Travel Research Agent

Answers hard travel questions by planning the research, checking the evidence and citing every claim.

> "I have an Indian passport and want somewhere warm and dry in December. Compare Vietnam, Thailand and Sri Lanka."

**Status:** Phase 4 of 8 is being finished: every claim is now checked by a second model. The agent does not beat the baseline on unseen questions yet. See [Progress.md](Progress.md).

## What works now

- 2,686 guides and 35,730 listings for Japan, Thailand and India, with old names such as Bombay also working
- Current country facts, with emergency numbers checked against official pages
- A second model (Groq `gpt-oss-120b`) checks every claim; claims it cannot verify are removed and listed
- Medical, legal and emergency questions get a fixed message to seek official help
- Monthly climate from ten years of daily weather (2016 to 2025) for all 30 featured places
- A source link, version and date for stored guides, and a report of known gaps
- Local search over 65,402 passages. It found 13 of 13 expected passages in a small test
- A simple AI answer with sources, which the agent must beat
- A research agent that plans, searches official sites first, grades its evidence, calculates in code and cites every claim. On 3 tuning questions about current prices it always cited the official site, and the baseline never did. On 8 unseen hard questions, asked twice, it had every expected fact in 9 of 16 answers, against 11 of 16: [what worked and what did not](docs/reports/phase-3-agent.md)

[Checked agent](docs/reports/phase-4-agent.md) | [Agent and baseline scores](docs/reports/phase-3-scores.md) | [Search scores](docs/reports/phase-2-search.md) | [Baseline scores](docs/reports/phase-2-baseline.md) and [what reading them showed](docs/reports/phase-2-baseline-review.md) | [Models and limits](docs/decisions/001-models-and-quotas.md) | [Coverage report](docs/reports/phase-1-coverage.md) | [Spot check: 30 of 30 saved listing details match their source](docs/reports/phase-1-spot-check.md)

**Privacy:** your question and the sources found are sent to Google Gemini, Groq and Tavily.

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
uv run tra ingest climate
uv run tra index
```

Run the first two lines in every new terminal, from the project folder. The first lets local scripts run in that window only.

The climate step takes about two hours because it respects a free service's limits. It can be stopped and run again.

### The website

Needs [Node.js](https://nodejs.org/). Build the pages once, then start the local server:

```powershell
cd web; npm install; npm run build; cd ..
uv run tra write-guides
uv run tra serve
```

Open http://127.0.0.1:8765. The server listens on this computer only. `tra write-guides` writes the 33 featured guides; it uses Gemini and Groq quota (Groq allows 100 requests a day, so it can take two or three days) and can be run again: it skips guides already written. Other places are written the first time they are opened.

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
| `uv run tra eval-agent --name 1` | Scores the agent on 28 questions, or the baseline with `--system baseline`. Uses free AI and web quota |
| `uv run tra coverage` | Writes the coverage report |
| `uv run tra spot-check` | Writes 30 random values to check |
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
