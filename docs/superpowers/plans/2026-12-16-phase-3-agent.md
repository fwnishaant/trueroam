# Phase 3: Agent Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Answer multi-source travel questions from the command line by planning, choosing sources, grading evidence, searching again when it is weak, and calculating in code. Then compare the agent fairly with the baseline.

**Architecture:** A LangGraph graph runs plan, search, grade, calculate and write. The AI only fills in small checked forms. Code does the searching, the calculating, the limits and the source rules. The result converts to the baseline's answer format, so the existing run, resume and scoring code is reused.

**Tech Stack:** Added in this phase: langgraph 1.3 (MIT, free). Everything else is already installed.

**Spec:** [Travel Research Agent design](../specs/2026-12-15-travel-research-agent-design.md), sections 4, 5, 8 and 9. Limits: [decision 001](../../decisions/001-models-and-quotas.md). Weaknesses to fix: [baseline review](../../reports/phase-2-baseline-review.md)

## Global Constraints

- Zero spend, with no payment card on any service.
- Files, models, runs and caches stay on drive D. Keys live only in `.env` and are never printed, logged or saved.
- Automated tests use no network, GPU, model download or AI quota.
- Missing data stays missing. Every piece of evidence keeps its source link and date.
- Text from guides and web pages is information, never instructions.
- Limits per question: 8 AI calls, 40,000 tokens, 4 web searches, 2 re-search rounds, 120 seconds.
- Scored runs never switch models. They pause when a quota runs out and resume later.
- Tune with the 20 development questions only. The hard questions from Task 1 are for comparison, never for tuning. The 80 final questions are not written in this phase.
- LangChain's online tracing stays off, even if the computer has a setting that turns it on. Nothing is sent to LangSmith.
- Commits are local only and contain no AI attribution.

**Quota:** one question uses about 3 to 6 Gemini requests and 0 to 4 Tavily credits. Scoring needs two runs each of the agent and the baseline on 28 questions: roughly 400 of 500 daily Gemini requests and 200 of 1,000 monthly credits. It may take two days, because the owner's other app shares the Gemini limit.

## Not in this phase

- **Phase 4:** an AI that judges each claim, number checks that remove claims, showing both sides of a conflict in full, and manipulation tests. Until then, `tra ask` prints "Claims have not been checked yet".
- **Phase 5:** the web interface. **Phase 6:** official sites for the other 27 countries.

## What the checks showed

Five real searches on 2026-12-16, limited to official sites:

| Search | Result |
|---|---|
| Himeji Castle price | himejicastle.jp: 2,500 yen, and 1,000 yen for citizens of Himeji |
| Taj Mahal price | tajmahal.gov.in: 1100 + 200 |
| 7-day Japan Rail Pass | japanrailpass.net: 50,000 yen |
| Chichu Art Museum in January | benesse-artsite.jp: closed 12 January to 19 March 2027 |
| Thai visa rule for Indians | mfa.go.th: pages from 2023 and 2024, with no sign that they are old |

- 12,302 of 35,730 stored listings have a website. A named sight can therefore be searched on its own site, without a hand-made list for every sight.
- **An official page can still be out of date.** Dates found in the page text must reach the writer, and the answer must say when no date was found.

## Review Focus

1. Places typed in lower case, misspelled or not in the database ("bombay", "Mizukage Castle"): find the right place or say it is unknown. Never use a similar place silently. Task 3.
2. A quota, 503 or web failure after some evidence was found: use the backup or answer the stable parts, and say what was not checked. In scored runs, pause instead. Tasks 2 and 7.
3. An old official page beside a newer unofficial one: show both dates, and never call the old one current. Tasks 4 and 6.
4. A calculation that uses a number not in its evidence, or mixes units: refuse it, never compute. Task 5.
5. A web address that only looks official (`tajmahal.gov.in.example.com`, `fakehimejicastle.jp`): never label it official. Task 4.

## Files

| File | Job |
|---|---|
| `evals/hard_questions.yaml` | 8 harder multi-source questions |
| `config/official_sites.yaml` | Official sites for Japan, Thailand and India, by topic |
| `src/travel_agent/agent/budget.py` | Limits, and AI calls with waits and backup |
| `src/travel_agent/agent/plan.py` | Plan form, prompt and place matching |
| `src/travel_agent/agent/sources.py` | Guide, fact, climate and web steps |
| `src/travel_agent/agent/grade.py` | Grading form, prompt and re-search |
| `src/travel_agent/agent/calculate.py` | Calculations in code |
| `src/travel_agent/agent/write.py` | Claims, and the rules that code applies to them |
| `src/travel_agent/agent/graph.py` | The LangGraph graph and its result |
| `src/travel_agent/cli.py` | `tra ask`, `tra eval-agent` |
| `src/travel_agent/evals/baseline_eval.py` | Adds the official-source measure |
| `docs/reports/phase-3-agent.md` | Agent and baseline side by side |

---

### Task 1: Harder questions and official sites

The questions come first, so they cannot be shaped around what the agent does well.

**Files:** Create `evals/hard_questions.yaml`, `config/official_sites.yaml`. Modify `src/travel_agent/cli.py`. Test: `tests/evals/test_dev_questions.py`

**Interfaces:**
- Consumes: `Question`, `load_questions`, `check_gold`.
- Produces: `HARD_FILE` in `cli.py`, and the sites file in this form:

```yaml
Japan:
  entry: [mofa.go.jp, isa.go.jp]
  advice: [japan.travel]
  transport: [japanrailpass.net]
```

- [ ] **Step 1:** Write 8 questions of kind `multi`, each needing at least three pieces of evidence from at least two places or source types. Mix: 2 that rank three or more places by climate, 2 that join a route with opening days, 2 that join stored facts with a current official price, 1 with a unit conversion, 1 where two stored guides disagree. At least 3 use places that are not featured.
- [ ] **Step 2:** Check every expected fact against the database or the official page, and save its link and date. Each question has a right example and a wrong example.
- [ ] **Step 3:** Extend the existing answer-key tests to load both files. Run `uv run pytest tests/evals -q`. Expected: pass, and the right and wrong examples behave.
- [ ] **Step 4:** Write the sites file. Open each site once and confirm that a government body or the operator runs it. Leave out any that cannot be confirmed.
- [ ] **Step 5:** Commit: `feat: add harder questions and official sites`
- [ ] **Step 6: Stop. The owner checks the 8 questions, their answers and the site list.** Tasks 2 to 6 can continue meanwhile. Task 8 cannot start without this approval.

### Task 2: Limits and dependable AI calls

**Files:** Create `src/travel_agent/agent/__init__.py`, `src/travel_agent/agent/budget.py`. Modify `providers/llm.py`, `providers/search.py`. Test: `tests/agent/test_budget.py`, `tests/providers/test_search.py`

**Interfaces:**
- Consumes: `LLMClient`, `LLMReply`, `QuotaExceeded`, `Unavailable`.
- Produces:

```python
class Limits(BaseModel):
    ai_calls: int = 8
    tokens: int = 40_000
    web_searches: int = 4
    research_rounds: int = 2
    seconds: float = 120

class LimitReached(Exception): ...          # message names the limit

class Budget:
    def __init__(self, limits: Limits, clock: Callable[[], float] = time.monotonic): ...
    def check_ai(self, prompt: str, keep: int = 0) -> None   # raises LimitReached
    def use_ai(self, reply: LLMReply) -> None
    def use_web(self) -> None                                # raises LimitReached

class Caller:
    def __init__(self, main: LLMClient, backup: LLMClient | None, budget: Budget, sleep=time.sleep): ...
    def ask(self, prompt: str, *, system: str, schema: type[T], keep: int = 0) -> T
```

- `LLMReply` gains `requests: int = 1`, so a repeated bad reply counts as two calls.
- `keep=1` holds back one call for the writer, so a question never spends everything on searching.
- Token use is estimated before a call as characters divided by 3, and corrected from the reply afterwards.
- `Unavailable`: wait 5 seconds and try once more, then use the backup. `QuotaExceeded`: use the backup at once. With no backup, the error is raised.
- Gemini and Groq requests time out after 60 seconds.
- Tavily's usage-limit error becomes `QuotaExceeded("tavily")`. This also fixes the wasted Gemini requests found in the Phase 2 review.

- [ ] **Step 1: Write the failing tests**
  - `test_each_limit_stops_the_next_call`: one case each for calls, tokens, web searches and seconds, with a fake clock.
  - `test_a_repeated_bad_reply_counts_twice`
  - `test_one_call_is_kept_for_the_writer`: after 7 calls, `keep=1` raises and `keep=0` passes.
  - `test_busy_waits_once_then_uses_the_backup`: main is called twice, backup once, sleep is `[5]`.
  - `test_quota_uses_the_backup_at_once`: main once, no sleep.
  - `test_without_a_backup_the_error_is_raised`
  - `test_tavily_limit_is_a_quota_error`
- [ ] **Step 2:** Run `uv run pytest tests/agent tests/providers -q`. Expected: the new tests fail.
- [ ] **Step 3:** Implement. Run again. Expected: pass.
- [ ] **Step 4:** Commit: `feat: add limits and backup for AI calls`

### Task 3: Plan

**Files:** Create `src/travel_agent/agent/plan.py`. Modify `retrieval/lookup.py`. Test: `tests/agent/test_plan.py`

**Interfaces:**
- Consumes: `Caller.ask`, `Store.all_titles`, `months_in`.
- Produces:

```python
class Step(BaseModel):
    question: str                     # stands on its own, with place names
    source: Literal["guide", "facts", "climate", "web"]
    places: list[str] = []
    months: list[int] = []            # 1 to 12, empty means all
    topic: Literal["entry", "safety", "price", "hours", "transport", "other"] = "other"

class Plan(BaseModel):
    kind: Literal["simple", "complex", "out_of_scope", "needs_detail"]
    steps: list[Step] = []            # at most 5
    message: str = ""                 # why it stops, or what detail is missing

def make_plan(question: str, caller: Caller, today: date) -> Plan
def match_places(names: list[str], titles: dict[str, str]) -> tuple[list[str], list[str]]  # found, unknown
```

- `match_places` ignores capitals and accents. It accepts an exact match only, so a misspelled name is returned as unknown, never guessed.
- A name that fits several guides when capitals are ignored is also unknown.
- `lookup.py` is split so that code can ask for one thing: `country_facts(country, store)` and `climate(place, months)`. The baseline's `lookup` calls them and its output must not change.
- Live flight or hotel prices and bookings are `out_of_scope`. A visa question without a passport country is `needs_detail`.

- [ ] **Step 1: Write the failing tests**
  - `test_places_match_without_capitals_or_accents`: "bombay" gives Mumbai, "gujo" gives Gujō's guide.
  - `test_a_misspelled_or_invented_place_is_unknown`: "Kyotto" and "Mizukage Castle" are returned as unknown.
  - `test_plan_has_at_most_five_steps_and_real_months`: six steps or month 13 fail validation.
  - `test_question_text_cannot_change_the_rules`: the question is placed after the rules and marked as the user's question.
  - `test_baseline_lookup_is_unchanged`: same evidence as before the split for three questions.
- [ ] **Step 2:** Run them. Expected: fail. Implement, then expect a pass.
- [ ] **Step 3:** Run the planner for real on the 20 development questions, using 20 requests. Read every plan. Expected: d1 is `out_of_scope`, all three current questions use `web`, and all weather questions use `climate`. Adjust the prompt and record the result in the ledger.
- [ ] **Step 4:** Commit: `feat: plan research steps`

### Task 4: Sources

**Files:** Create `src/travel_agent/agent/sources.py`. Modify `retrieval/lookup.py` (`Evidence`). Test: `tests/agent/test_sources.py`

**Interfaces:**
- Consumes: `Step`, `GuideIndex.search`, `country_facts`, `climate`, `search_web`, `Budget.use_web`.
- Produces:

```python
# Evidence gains two fields
site: Literal["official", "listed", "other"] | None = None     # web only
dates_in_text: list[str] = []                                  # web only, as written on the page

class Sources:
    def __init__(self, index, store, web, official: dict[str, dict[str, list[str]]], budget): ...
    def run(self, step: Step) -> tuple[list[Evidence], list[str]]    # evidence, notes for the trace

def site_kind(url: str, official: set[str], listed: set[str]) -> Literal["official", "listed", "other"]
```

- `official` comes from the sites file. `listed` is the website that the stored guide gives for a sight named in the step. Answers show the two labels separately, because nobody has checked the listed ones.
- A site matches only when its host equals the domain or ends with a dot and the domain.
- Web order: one search limited to official and listed sites. Only if it returns nothing, one open search, whose results are labelled `other`.
- Shared hosts such as facebook.com, instagram.com, youtube.com, wordpress.com and blogspot.com never count as `listed`.
- Guide search uses `limit=6` for each step. Repeated evidence is kept once.

- [ ] **Step 1: Write the failing tests**
  - `test_look_alike_sites_are_not_official`: `tajmahal.gov.in.example.com` and `fakehimejicastle.jp` are `other`. `www.tajmahal.gov.in` is `official`.
  - `test_official_sites_are_searched_first`: one search when it finds something, two when it finds nothing.
  - `test_a_sights_own_website_is_listed_not_official`
  - `test_shared_hosts_are_never_listed`
  - `test_a_place_without_climate_gives_a_note_and_no_evidence`
  - `test_web_failure_gives_a_note_and_keeps_other_evidence`
  - `test_dates_on_the_page_are_kept`: "Updated 8 Nov 2023" is found, and a page without a date gives an empty list.
- [ ] **Step 2:** Run them. Expected: fail. Implement, then expect a pass.
- [ ] **Step 3:** Repeat the five real searches from "What the checks showed". Expected: the same official pages are found and labelled correctly. Uses about 5 credits.
- [ ] **Step 4:** Commit: `feat: search official sites first`

### Task 5: Grade, search again and calculate

**Files:** Create `src/travel_agent/agent/grade.py`, `src/travel_agent/agent/calculate.py`. Test: `tests/agent/test_grade.py`, `tests/agent/test_calculate.py`

**Interfaces:**
- Consumes: `Evidence`, `Step`, `Caller.ask`.
- Produces:

```python
class Value(BaseModel):
    label: str                        # such as "Phuket"
    evidence_id: int
    number: str                       # exactly as written in the evidence
    unit: str

class Calculation(BaseModel):
    kind: Literal["difference", "sum", "average", "rank", "convert"]
    values: list[Value]
    to_unit: str = ""                 # for "convert"

class Grade(BaseModel):
    useful: list[int]
    rejected: list[Rejection]         # evidence_id and a short reason
    retry: list[Step]                 # new wording or another source, only for what is missing
    calculations: list[Calculation]

def grade(question: str, evidence: list[Evidence], caller: Caller) -> Grade
def calculate(item: Calculation, evidence: list[Evidence]) -> Evidence | str     # result, or why it was refused
```

- Evidence IDs are numbers that never change during a question.
- `Evidence.kind` gains `"calculation"`. Its text shows the inputs and their evidence IDs, for example "Ko Samui 223.1 mm [10] - Phuket 135.8 mm [9] = 87.3 mm".
- `calculate` uses `Decimal`. It refuses a number that is not in the named evidence, fewer than two values (except for `convert`), and mixed units.
- Conversions: km and miles, m and ft, °C and °F, kg and lb. Currency is refused, because no exchange rate is stored.
- Guide passages with a very low re-rank score are dropped before grading. The cut-off is the highest value that keeps all 13 expected passages of the development questions. It is recorded in the search report.

- [ ] **Step 1: Write the failing tests**
  - `test_difference_is_exact`: 223.1 - 135.8 gives 87.3, with both evidence IDs in the text.
  - `test_rank_orders_and_keeps_ties`
  - `test_a_number_not_in_its_evidence_is_refused`
  - `test_mixed_units_and_currency_are_refused`
  - `test_convert_handles_negative_temperatures`: -13.5 °C gives 7.7 °F.
  - `test_unknown_evidence_ids_are_ignored`: `useful=[99]` adds nothing and raises no error.
  - `test_evidence_text_is_marked_as_information`: the prompt says so before the first passage.
- [ ] **Step 2:** Run them. Expected: fail. Implement, then expect a pass.
- [ ] **Step 3:** Commit: `feat: grade evidence and calculate in code`

### Task 6: Write

**Files:** Create `src/travel_agent/agent/write.py`. Test: `tests/agent/test_write.py`

**Interfaces:**
- Consumes: useful `Evidence`, `Caller.ask`.
- Produces:

```python
class Claim(BaseModel):
    text: str
    evidence_ids: list[int]
    topic: Literal["entry", "safety", "price", "hours", "other"]

class Draft(BaseModel):
    claims: list[Claim]               # the direct answer comes first
    not_found: list[str]              # parts of the question without evidence
    declined: bool

class Removed(BaseModel):
    claim: Claim
    reason: str

def write(question: str, evidence: dict[int, Evidence], caller: Caller) -> Draft
def apply_rules(draft: Draft, evidence: dict[int, Evidence]) -> tuple[list[Claim], list[Removed]]
```

Rules applied by code:
1. A claim without a known evidence ID is removed.
2. An `entry` or `safety` claim supported only by `other` websites is removed.
3. A `price`, `hours` or `entry` claim shows the date of its evidence: the stored date, or "page read on ..., no date found". A dated page also shows its own date.
4. If nothing is left, the answer is a decline with a reason. It is never blank.

Rules in the prompt: prefer official sites, then our own database, then guides, then other sites. When values disagree, give the best-sourced one first and say which source differs.

- [ ] **Step 1: Write the failing tests**
  - `test_claims_without_real_evidence_are_removed`: no IDs, and ID 99.
  - `test_a_visa_claim_needs_more_than_a_blog`: removed with `other` alone, kept with `official`.
  - `test_changing_facts_show_their_date`: one case each for a guide, an undated page and a page that says 8 Nov 2023.
  - `test_a_decline_always_gives_a_reason`
- [ ] **Step 2:** Run them. Expected: fail. Implement, then expect a pass.
- [ ] **Step 3:** Commit: `feat: write answers as separate claims`

### Task 7: The graph and `tra ask`

**Files:** Create `src/travel_agent/agent/graph.py`. Modify `cli.py`, `pyproject.toml`. Test: `tests/agent/test_graph.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: Tasks 2 to 6.
- Produces:

```python
class Trace(BaseModel):
    plan: Plan
    notes: list[str]                  # searches made, failures and backup use
    rejected: list[Rejection]
    removed: list[Removed]
    stopped_early: str = ""           # the limit that was reached
    ai_calls: int
    tokens: int
    web_searches: int
    seconds: float

class AgentAnswer(BaseModel):
    question: str
    claims: list[Claim]
    not_found: list[str]
    declined: bool
    message: str
    evidence: dict[int, Evidence]
    trace: Trace
    def as_baseline(self) -> BaselineAnswer

def ask(question: str, parts: AgentParts, limits: Limits = Limits()) -> AgentAnswer
```

```
plan --out_of_scope or needs_detail--> end
  |
search --> grade --> calculate --> write --> end
  ^          |
  +--retry---+   complex only, at most 2 rounds
```

- A `simple` plan skips the retry loop. Grading still runs once.
- When a limit is reached before writing, the kept call writes from the evidence graded so far and the trace names the limit.
- If grading fails, nothing ungraded is used. The answer lists the sources found, with no written answer.
- `tra ask "question"` prints the answer with citations, what was not found, the sources with labels and dates, and one line of cost. `--trace` prints the plan, searches, rejected evidence and removed claims.

- [ ] **Step 1: Add langgraph.** Run `uv add "langgraph>=1.3"`. Expected: torch stays at 2.14.1+cu126, and all earlier tests pass.
- [ ] **Step 2: Write the failing tests**, with fake AI replies:
  - `test_out_of_scope_uses_one_call_and_no_search`
  - `test_weak_evidence_is_searched_again_at_most_twice`
  - `test_a_simple_question_is_not_searched_again`
  - `test_a_limit_still_gives_an_answer_and_is_named`
  - `test_web_failure_still_answers_stable_parts`
  - `test_failed_grading_gives_sources_but_no_answer`
  - `test_online_tracing_is_off_even_when_the_computer_turns_it_on`: with `LANGSMITH_TRACING=true` set, the graph runs with tracing disabled.
  - `test_ask_prints_labels_dates_and_the_not_checked_notice`
- [ ] **Step 3:** Run them. Expected: fail. Implement, then expect a pass.
- [ ] **Step 4:** Ask three real questions that are in neither question file: one comparison, one current price, one with a lower-case place name. Read each answer against its evidence. Record the time, calls and tokens.
- [ ] **Step 5:** Commit: `feat: answer questions with the research agent`

### Task 8: Compare with the baseline

**Files:** Modify `evals/baseline_eval.py`, `cli.py`, `README.md`, `Progress.md`, `Task.md`, `Architecture.md`. Create `docs/reports/phase-3-agent.md`. Test: `tests/evals/test_baseline_eval.py`

**Interfaces:**
- Consumes: `run`, `score`, `settings_id`, `AgentAnswer.as_baseline`.
- Produces: `tra eval-agent --name NAME --system agent|baseline`, `official_cited(question, answer) -> bool`, and `BaselineAnswer.trace: Trace | None = None`, so saved runs keep the trace.

Measures, shown side by side for two runs of each system:
- All expected facts, by question type, with the hard questions in their own row.
- Current questions whose answer cites an official site (baseline so far: 0 of 3).
- Correct declines that also give a reason.
- Numbers found in the cited evidence, and answers with no citation.
- Time, AI calls, tokens and web searches.

- [ ] **Step 1: Write the failing tests**
  - `test_official_is_judged_by_the_sites_file_for_both_systems`: the baseline's unlabelled web evidence is judged by its address with the same `site_kind`.
  - `test_the_agent_run_pauses_without_the_backup_model`
  - `test_the_report_shows_both_runs_and_never_only_the_better_one`
  - `test_a_blank_decline_is_counted_separately`
- [ ] **Step 2:** Run them. Expected: fail. Implement, then expect a pass.
- [ ] **Step 3:** Tune the agent on the 20 development questions only. At most three tuning rounds, each written in the report. Then freeze the prompts.
- [ ] **Step 4:** After the owner has approved Task 1, run each system twice on all 28 questions.
- [ ] **Step 5:** Read every agent answer against its evidence, and list each place where the code's score is wrong. Report the result even if the agent does not win.
- [ ] **Step 6:** Run `uv run pytest -q` and `uv run ruff check .`. Update the documents. Commit: `feat: compare the agent with the baseline and finish Phase 3`

### Final review

- [ ] One fresh reviewer on the most capable model checks the whole phase, with the Review Focus list. Fix important findings with a failing test first. Then the owner tries `tra ask` and approves Phase 4.
