# Travel Research Agent

Answers hard travel questions by planning the research, checking the evidence and citing every claim.

> "I have an Indian passport and want somewhere warm and dry in December. Compare Vietnam, Thailand and Sri Lanka."

**Status:** Phase 1 of 8, the travel database, is built. Search and the agent come next. See [Progress.md](Progress.md).

## What works now

- 2,686 guides and 35,730 listings for Japan, Thailand and India, with old names such as Bombay also working
- Current country facts, with emergency numbers checked against official pages
- Monthly climate from ten years of daily weather (2016 to 2025) for all 30 featured places
- A source link, version and date for stored guides, and a report of known gaps

[Models and limits](docs/decisions/001-models-and-quotas.md) | [Coverage report](docs/reports/phase-1-coverage.md) | [Spot check: 30 of 30 saved listing details match their source](docs/reports/phase-1-spot-check.md)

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
```

Run the first two lines in every new terminal, from the project folder. The first lets local scripts run in that window only.

The climate step takes about two hours because it respects a free service's limits. It can be stopped and run again.

## Commands

| Command | What it does |
|---|---|
| `uv run tra show Kyoto` | Everything stored about a place |
| `uv run tra download --refresh` | Gets newer Wikivoyage files, if there are any |
| `uv run tra coverage` | Writes the coverage report |
| `uv run tra spot-check` | Writes 30 random values to check |
| `uv run tra check-keys` | Tests the API keys in `.env` |
| `uv run tra compare-models` | Scores AI models on ten fixed cases |
| `uv run pytest` | Runs the tests, with no network or AI use |

## Project files

[Product](Product.md) | [Architecture](Architecture.md) | [Design](Design.md) | [Rules](Rules.md) | [Tasks](Task.md) | [Progress](Progress.md) | [Memory](Memory.md)

## Credits

- Travel guides: [Wikivoyage](https://en.wikivoyage.org/) contributors, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Text is cleaned and restructured.
- Weather: [Open-Meteo](https://open-meteo.com/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Averages are calculated from its daily data.
- Country facts: [Wikidata](https://www.wikidata.org/), CC0.
