# Architecture

## Data flow

```
Wikivoyage dump --> parse --> assign country --+
Wikidata ---------> current facts -------------+--> SQLite --> place profiles
Open-Meteo -------> monthly averages ----------+       |
                                                       v
                    Phase 2+: LanceDB search --> agent --> claim check --> answer
                                                  ^
                                    Tavily (official sites first)
```

The agent is a LangGraph graph. Its limits for one question are 8 AI calls, 40,000 tokens, 4 web searches, 2 extra search rounds and 120 seconds.

```
plan --cannot be answered--> end
  |
search --> grade --> calculate --> write --> end
  ^          |
  +--again---+   only for complex questions
```

## Code areas

| Area | Job | Phase |
|---|---|---|
| `ingest` | Download, parse and save source data | 1 |
| `store` | All reads and writes to SQLite | 1 |
| `providers` | Gemini, Groq and Tavily | 1 |
| `reports` | Coverage and accuracy checks | 1 |
| `retrieval` | Keyword and meaning-based search, re-ranking | 2 |
| `agent` | Plan, grade, write and check | 3-4 |
| `api`, `web` | Backend and interface | 5 |
| `evals` | Tests against the simple RAG baseline | 2, 7 |

## Where things live

| What | Where |
|---|---|
| Code and documents | `D:\Projects\travel-research-agent` |
| Downloads, database, caches, tools, Python environment | `D:\travel-agent-data` |
| API keys | `.env` in the project folder, never in Git |

## Main decisions
- **Hybrid:** search runs locally; free cloud AI plans, writes and checks.
- **Numbers never come from the AI.** They come from the database or a cited page, and code does the maths.
- **The checker is a different model from the writer** whenever quotas allow.
- **The AI never writes SQL.** It picks from fixed query functions.
