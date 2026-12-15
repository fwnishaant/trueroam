# Travel Research Agent: Design

Date: 2026-12-15
Status: approved by the owner on 2026-12-15

## 1. Why we are building this

A portfolio project for AI engineer job applications, based on Project 7 (Agentic RAG Research Assistant) in the "10 RAG Projects" guide. It must be easy for any recruiter to understand, feel like a high-end product, be as accurate as a zero budget allows, and give its owner measured results to defend in an interview.

**What it does:** answers hard travel questions by planning the research, choosing sources, checking the evidence, and citing every claim.

> "I have an Indian passport and want somewhere warm and dry in December. Compare Vietnam, Thailand and Sri Lanka."

## 2. Goals and limits

**Goals**
- Every factual claim links to the passage, database record or web page behind it.
- Numbers come from the database or a cited page. Code does the calculations.
- It says when evidence is missing, weak or conflicting.
- The user can see the plan, searches, rejected evidence, checks and cost.
- Results are measured against simple single-pass RAG, whatever the outcome.

**Not included**
- Bookings, live flight or hotel prices, or exact trip costs.
- Guarantees about visas, safety or health. It links to the official page instead.
- User accounts, payments, a mobile app, or languages other than English.

**This fails if** it invents facts, hides uncertainty, reports untested accuracy figures, or presents recorded demo answers as live ones.

**Constraints**
- Zero spend, with no payment card on any service.
- Windows 11 laptop, RTX 4050 with 6 GB of GPU memory, no Docker.
- Free AI and web-search quotas are small and can change.
- Open-Meteo's free service is for non-commercial use only.

## 3. Approaches considered

| Approach | Trade-off | Decision |
|---|---|---|
| Fully local AI | No quotas, but small models are weaker at planning and checking | Rejected |
| All cloud AI | Simplest, but free limits run out quickly | Rejected |
| **Hybrid:** local search, code for numbers, cloud AI for planning, writing and checking | More parts, and full tests may take several days | **Chosen by the owner** |

## 4. Countries and places

**Full coverage:** 30 countries, including every place in them that has a Wikivoyage guide. Each country gets a checked list of official sites.

- **Featured places** (about 10 per country, 300 in total): climate, guide and manual are prepared in advance.
- **All other places:** the guide text is stored and searchable from the start. Climate, guide and manual are prepared and checked on first search, then saved.
- Places with very little source text are labelled "Limited information".

- **Asia and Middle East:** India, Japan, Thailand, Vietnam, Indonesia, Singapore, Sri Lanka, Nepal, United Arab Emirates, Turkey, South Korea, Malaysia, Maldives
- **Europe:** France, Italy, Spain, United Kingdom, Switzerland, Greece, Germany, Netherlands, Portugal
- **Rest of the world:** United States, Australia, Egypt, South Africa, Canada, Mexico, Brazil, New Zealand

**Basic coverage:** every other country with a Wikivoyage guide gets that country-level guide and key facts, with live web search for the rest. The app labels it "Basic coverage". Accuracy results apply only to the 30 full-coverage countries.

**Why 30:** it is broad enough to feel global, while the official sites can still be checked by hand and every country can appear in the tests. More can be added later with the same process.

Featured places mix major cities, nature, beaches and historic sites. For Singapore, districts count as places; for the Maldives, islands and atolls do. The featured list lives in one editable file.

### What "everything about a place" means

| Area | Contents | Source |
|---|---|---|
| Overview | History, character, districts | Wikivoyage |
| Getting there and around | Airports, trains, local transport | Wikivoyage |
| Things to see and do | Sights, activities, day trips | Wikivoyage |
| Food, drink and shopping | Local dishes, areas, markets | Wikivoyage |
| Where to stay | Areas and types of stay, not live prices | Wikivoyage |
| Safety, health and customs | Common risks, etiquette, dress | Wikivoyage, plus official advisories from the web |
| Climate | Average temperature, rainfall and rainy days for each month | Open-Meteo, 10 years |
| Practical facts | Currency, languages, time zone, plugs, emergency numbers, driving side | Wikidata |
| Things that change | Visas, advisories, entry fees, opening hours, closures | Official websites, checked live |

We store every useful section these sources provide. No source is complete, so each place gets a coverage record, and the app shows gaps instead of filling them with guesses. Every stored fact keeps its source version and date. Guide listings carry their last-edited date, so old prices and opening hours are shown as possibly outdated.

### Travel guide and manual

Searching for a country or place opens its guide, with no question needed. It has two parts:

- **Guide (what to experience):** overview, best months, top sights and activities, food, areas to stay, and suggested 1, 3 and 5-day plans for places, or a suggested route for countries.
- **Manual (how to do it):** a before-you-go checklist, entry rules, arrival, getting around, money, phone and internet, plugs, customs, safety, health and emergency numbers.

How it behaves:

- Guides are written from stored sources and pass the same claim checks as answers. Featured guides are ready in advance. Others are written on first search, which uses AI quota once.
- Entry rules and other changing facts are not written in advance. The user presses "Check latest", gives their passport country if needed, and gets official sources with the date checked.
- Day plans group nearby sights using map coordinates. Travel times are shown only when a source supports them.
- "Personalise" uses the agent to adapt a guide to the month, trip length and interests.
- Guides can be saved as a PDF through the browser's print option, with sources included.
- Sections without enough evidence say so. Basic-coverage countries show the source sections and facts, without day plans.

## 5. How it works

```
Question
   |
[1 Plan] -> out of scope? explain and stop
   |
   |-- travel guides  (local search)
   |-- facts database (fixed, safe queries)
   |-- live web       (official sites first)
   |
[2 Grade evidence] -- weak? rewrite and search again (max 2 times)
   |
[3 Calculate in code]
   |
[4 Write answer as separate claims, each with evidence]
   |
[5 Check each claim] -> remove anything unsupported
   |
Answer + sources + research trace
```

1. **Plan.** One AI call labels the question simple, complex or out of scope, and splits complex ones into at most 5 sub-questions, each assigned to a source. Simple questions skip the re-search loop. If a needed detail is missing, such as the passport for a visa question, the app asks for it.
2. **Search and grade.**
   - Guides: keyword and meaning-based search are combined, then a local model re-ranks the results.
   - Facts: the AI picks from fixed query functions, such as monthly climate or country facts. It never writes SQL.
   - Web: a list of official sites for each country is searched first. Other sites are a labelled fallback, and cannot support a visa or safety claim by themselves.
   - Local re-ranking scores filter out clearly irrelevant evidence. One AI call grades the rest.
3. **Calculate.** Comparisons, averages, rankings and unit conversions are done in code.
4. **Write.** The AI receives only the accepted evidence and returns a list of claims with evidence IDs.
5. **Check.** Code confirms that every evidence ID exists and every number matches its source. A different AI model from the writer, when available, then judges whether the evidence supports each claim.

**Claim labels:** *Supported* claims stay. *Disputed* claims stay, with both sides shown. *Unverified* claims are removed from the answer and listed under "Couldn't verify". Changing facts also show the date checked.

### Limits per question

At most 8 AI calls, 40,000 tokens, 4 web searches, 2 re-search rounds and 120 seconds. When a limit is reached, the app answers from the evidence it has checked and says it stopped early. These are starting values, adjusted once real quotas are confirmed.

### When something fails

- **AI quota used up:** switch to the second provider. If both are out, say so and show when to try again.
- **Web search unavailable:** answer the stable parts and mark current facts as unchecked.
- **AI returns a badly formed reply:** retry once, then stop with a clear error.
- **Final check cannot run:** show the sources found, but no written answer.

### Safety and privacy

- Text from guides and web pages is treated as information, never as instructions. Tests include pages that try to manipulate the agent.
- Keys stay in a `.env` file that is excluded from GitHub.
- The app tells users that questions and evidence are sent to outside AI services.
- Medical, legal and emergency questions are directed to official help.

## 6. Technology

| Part | Choice | Reason |
|---|---|---|
| Language | Python 3.12, managed with uv | Safer library support than 3.15 |
| Agent | LangGraph, Pydantic | Controlled steps and validated AI output |
| Cloud AI | Gemini Flash-Lite to plan and write; a Groq-hosted model to check | Free plans, and the checker is independent |
| Search index | LanceDB | Runs without Docker and suits a collection this large |
| Local models | bge-small-en-v1.5 embeddings, BM25, bge-reranker-v2-m3 | Should fit in 6 GB together |
| Facts | SQLite | Simple and free |
| Web search | Tavily | 1,000 free credits a month |
| App | FastAPI, React, TypeScript | Live progress and a polished interface |
| Tests | pytest, GitHub Actions | Automatic checks without using AI quota |

Exact AI models are settings. Phase 1 confirms the real limits and compares the available models on a few questions before we commit.

Large files (the Python environment, models and indexes) go outside OneDrive in `D:\travel-agent-data`, to avoid sync problems and because drive C has little free space. Code stays in the project folder.

**Code areas:** `ingest` (build the data), `retrieval` (search), `agent` (plan, grade, write, check), `providers` (AI and web services, quotas, cache), `api`, `web` (interface), and `evals` (tests and reports).

## 7. Interface

```
+----------------------------------------------------------+
|  Ask a travel question...                        [Ask]   |
+------------------------------------+---------------------+
|  ANSWER                            |  RESEARCH TRACE     |
|  Thailand is the best match...     |  Plan: 4 steps      |
|    Supported [1][2]                |  Guides: 6 found    |
|                                    |  Web: 2 official    |
|  Comparison table                  |  Rejected: 3 (why)  |
|  Couldn't verify: ...              |  Claims: 9/10 OK    |
|  Sources, with date checked        |  6 calls, 21k tokens|
+------------------------------------+---------------------+
```

There are three screens: Ask, Guides (search a country or place to open its guide and manual), and Results (test scores). Before the interface is built, the owner chooses its look from mockups.

## 8. Proving accuracy

**100 test questions:** 30 single-source, 35 multi-source, 15 about current facts, and 20 it should decline or correct. They include lesser-known places, not only featured ones. Of these, 20 are used during development and 80 are kept aside for the final score.

Questions and answers are drafted from the sources, and the owner reviews them. Current-fact questions are scored on whether the answer matches the official page saved at that time.

**Guides:** claims in 30 guides, one per full-coverage country, are sampled and checked against their sources by the owner or the validated AI judge.

**Baseline:** simple RAG with the same writer model, the same guides and facts, and one web search, but no planning, retries or checking.

| Measure | Target |
|---|---|
| Numbers that match the source | 95% or more |
| Claims supported by their citation | 95% or more |
| Correct refusals | 90% or more |
| Multi-source accuracy | Higher than the baseline |
| Speed, AI calls, tokens and retries | Reported beside accuracy |

These are targets, not promises. An AI judge is only used after being compared with at least 30 answers scored by the owner. Test runs never switch models midway: they pause when a quota runs out and resume later.

## 9. Phases

Each phase ends with something working that the owner can try before the next one starts.

| Phase | We build | Done when |
|---|---|---|
| **1. Foundation** | Project setup, keys, quota check, data for Japan, Thailand and India | All three countries have place profiles and a coverage report |
| **2. Search and baseline** | Guide search, fact queries, simple RAG, 20 development questions | Search quality and baseline scores are recorded |
| **3. Agent** | Planning, source choice, web search, grading, retries, limits | Multi-source questions work from the command line |
| **4. Checking and safety** | Claim checks, refusals, conflict handling, manipulation tests | Unsupported claims are caught in tests |
| **5. Guides and interface** | Guides and manuals for the first three countries; Ask, Guides and Results screens | A user can search a place, read its guide and ask a question in a browser |
| **6. All countries** | Data, site lists and guides for the other 27 countries, plus basic coverage | Coverage report is complete for every place, and featured guides are ready |
| **7. Final testing** | Full test set, baseline comparison, failure report | Final scores are published, good or bad |
| **8. Launch** | GitHub page, free recorded demo, video script, resume lines, interview notes | A recruiter can understand and try it |

Climate data for the 300 featured places may take about 8 days to download in the background, because Open-Meteo counts long date ranges as many calls. The download can stop and resume. Writing about 330 guides in advance will also be spread over several days of free AI quota.

**Public demo:** a free static site replaying real saved answers and traces, clearly labelled as recorded. The live version runs on the laptop, because free hosting has too little memory for the local models.

## 10. Credits and licences

Wikivoyage text is credited, linked and shared under CC BY-SA 4.0. Open-Meteo is credited under CC BY 4.0. Wikidata is CC0. Photos are used only after their individual licences are checked. Web results show short passages and a link, not full copies.

## 11. What the owner needs to do

- Create free Gemini, Groq and Tavily keys and put them in `.env`.
- Approve each phase.
- Choose the interface style in Phase 5.
- Review the test answers and score at least 30 of them.

## 12. Left to the builder

Passage size, search settings, prompt wording, database layout, the exact featured list, and small library choices. These are decided using the 20 development questions, never the 80 held back.
