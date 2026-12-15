# Phase 1: Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a verified local travel database for every guide in Japan, Thailand and India, plus working connections to the free AI and search services.

**Architecture:** A Python package, `travel_agent`, reads the monthly Wikivoyage dump, works out which country each guide belongs to, and stores structured sections and listings in SQLite. Wikidata adds country facts and Open-Meteo adds monthly climate. Every stored item records its source, version and date. A `tra` command runs each step and shows the result.

**Tech Stack:** Python 3.12, uv, Pydantic, Typer, httpx, mwparserfromhell, SQLite, pytest, ruff, google-genai, groq, tavily-python

**Spec:** [Travel Research Agent design](../specs/2026-12-15-travel-research-agent-design.md)

## Global Constraints

- Zero spend, with no payment card on any service.
- Windows 11, no Docker. Python 3.12, managed with uv.
- Large files go in `D:\travel-agent-data` (setting `TRA_DATA_DIR`): downloads, database, cache and the Python environment. Code stays in the project folder.
- Keys live only in `.env`, which Git ignores. Never print, log or commit a key.
- Outside requests use the User-Agent `travel-research-agent/0.1`, with no personal details.
- Missing data is stored as missing. Never fill a gap with a guess or a default.
- Automated tests use no network and no AI quota. Live checks are separate commands.
- Commits are local only and contain no AI attribution. Nothing is pushed in this phase.

## Review Focus

1. A guide reached through a disambiguation page or redirect (for example, "Krabi") must resolve to a real destination or fail with a clear message. Task 5.
2. A broken, looping or missing parent link must leave a guide unassigned and reported, never placed in the wrong country. Task 5.
3. A download or climate run that is interrupted must continue without duplicates or half-written records. Tasks 3 and 7.
4. Listings with no edit date, an invalid date, or free-text prices must be kept, with their age marked unknown. Task 4.
5. Outdated Wikidata values, such as former capitals, must not appear as current facts. Task 6.

## What the source check showed (2026-12-15)

- The Wikivoyage dump is 133 MB, plus 1.4 MB of page properties. Both are dated 2026-12-01.
- Guides link to their parent with `{{IsPartOf|...}}` and give coordinates with `{{geo|lat|long}}`. Capitalisation varies.
- A page's type is in a template such as `{{guidecity}}`, `{{usabledistrict}}` or `{{guidecountry}}`.
- Listings contain `lastedit` dates. One Kyoto temple's price was last edited in 2020, so age must be shown.
- Wikidata returns several values for a country, including former capitals with an end date.
- Open-Meteo returned 10 years of daily data for Kyoto with no gaps.
- Goa, Phuket and Ko Samui are "region" guides, so regions must count as places too.

## File Structure

```
pyproject.toml, .env.example, .gitignore, README.md
config/countries.yaml          the 3 countries and their featured places
src/travel_agent/
  config.py                    settings and data folders
  cli.py                       the `tra` command
  models.py                    shared data types
  store.py                     SQLite tables, reads and writes
  providers/llm.py             Gemini and Groq behind one interface
  providers/search.py          Tavily
  providers/check.py           key check and model comparison
  ingest/download.py           resumable downloads
  ingest/dump.py               reads pages and page properties
  ingest/wikitext.py           turns a guide into sections and listings
  ingest/geography.py          assigns guides to countries
  ingest/facts.py              Wikidata
  ingest/climate.py            Open-Meteo and monthly averages
  ingest/pipeline.py           runs the steps in order
  reports/coverage.py          coverage report and spot-check sheet
tests/                         mirrors the package, with fixtures/
```

---

### Task 1: Project setup and settings

**Files:**
- Create: `pyproject.toml`, `.env.example`, `.gitignore`, `README.md`, `src/travel_agent/__init__.py`, `config.py`, `cli.py`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces: `Settings` with `data_dir: Path`, `gemini_api_key`, `groq_api_key`, `tavily_api_key` (each `SecretStr | None`), and properties `raw_dir`, `db_path`, `cache_dir`; `get_settings() -> Settings`; Typer app `app` exposed as `tra`

- [ ] **Step 1: Install uv** in its own environment at `D:\travel-agent-data\tools\uv`. `scripts/env.ps1` and `scripts/env.sh` keep uv, Python, caches and temporary files on drive D.
- [ ] **Step 2: Start the repository.** Run `git init -b main`. Create `.gitignore` covering `.env`, `.venv/`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/` and `*.sqlite`. `.env.example` lists `TRA_DATA_DIR=D:\travel-agent-data`, `GEMINI_API_KEY=`, `GROQ_API_KEY=` and `TAVILY_API_KEY=`.
- [ ] **Step 3: Write the failing tests**

```python
def test_paths_come_from_data_dir(tmp_path):
    s = Settings(data_dir=tmp_path, _env_file=None)
    assert s.raw_dir == tmp_path / "raw"
    assert s.db_path == tmp_path / "travel.sqlite"
    assert s.cache_dir == tmp_path / "cache"


def test_keys_are_hidden_when_printed(tmp_path):
    s = Settings(data_dir=tmp_path, gemini_api_key="secret-value", _env_file=None)
    assert "secret-value" not in repr(s)


def test_blank_key_counts_as_missing(tmp_path):
    assert Settings(data_dir=tmp_path, groq_api_key="", _env_file=None).groq_api_key is None
```

- [ ] **Step 4: Run** `uv run pytest tests/test_config.py -v`. Expected: FAIL, module not found.
- [ ] **Step 5: Implement `config.py`** with pydantic-settings. Key fields accept the names in `.env.example`; `data_dir` reads `TRA_DATA_DIR`.
- [ ] **Step 6: Run** `uv run pytest -v` and `uv run tra --help`. Expected: 3 passed, and the help text appears.
- [ ] **Step 7: Commit** as `chore: set up project and settings`. Check with `git check-ignore .env` first; it must print `.env`.

### Task 2: AI and search connections

**Files:**
- Create: `src/travel_agent/providers/llm.py`, `search.py`, `check.py`
- Modify: `src/travel_agent/cli.py`
- Test: `tests/providers/test_llm.py`, `tests/providers/test_check.py`

**Interfaces:**
- Consumes: `Settings`
- Produces:
  - `class LLMReply(BaseModel)`: `text: str`, `parsed: BaseModel | None`, `provider: str`, `model: str`, `input_tokens: int`, `output_tokens: int`, `latency_ms: int`
  - `class LLMClient(Protocol)`: `generate(prompt: str, *, system: str = "", schema: type[BaseModel] | None = None) -> LLMReply`
  - `GeminiClient(api_key, model)`, `GroqClient(api_key, model)`
  - `QuotaExceeded(provider: str, retry_after_s: float | None)`, `BadReply`
  - `search_web(api_key, query, *, include_domains=(), max_results=5) -> list[WebResult]`, where `WebResult` has `url`, `title`, `content`, `fetched_at`

- [ ] **Step 1: Write the failing tests,** using fake SDK clients:

```python
def test_rate_limit_becomes_quota_exceeded(groq_returning_429_after_7s):
    with pytest.raises(QuotaExceeded) as e:
        groq_returning_429_after_7s.generate("hi")
    assert e.value.provider == "groq"
    assert e.value.retry_after_s == 7


def test_invalid_structured_reply_is_retried_once(client_replying):
    client = client_replying("not json", '{"city": "Kyoto"}')
    assert client.generate("x", schema=City).parsed.city == "Kyoto"
    assert client.calls == 2


def test_second_invalid_reply_raises(client_replying):
    with pytest.raises(BadReply):
        client_replying("bad", "bad").generate("x", schema=City)


def test_missing_key_is_reported_without_a_request(settings_without_keys):
    rows = check_keys(settings_without_keys)
    assert {r.status for r in rows} == {"missing"}
```

- [ ] **Step 2: Run** `uv run pytest tests/providers -v`. Expected: FAIL.
- [ ] **Step 3: Implement the clients, `search_web` and `check_keys(settings) -> list[KeyStatus]`.** `KeyStatus` has `provider`, `status` (`ok`, `missing` or `failed`) and `detail`. Errors shown to the user never contain the key.
- [ ] **Step 4: Add `tra check-keys`.** It lists available models and makes one tiny request to each service. It prints Groq's limits from its response headers, and asks the owner to read Gemini's limits from AI Studio.
- [ ] **Step 5: Run** `uv run pytest tests/providers -v`. Expected: PASS.
- [ ] **Step 6: OWNER ACTION.** The owner copies `.env.example` to `.env` and adds the three keys. Then run `uv run tra check-keys`. Expected: three `ok` rows.
- [ ] **Step 7: Compare models.** Add `tra compare-models`, which runs 10 fixed prompts in `src/travel_agent/providers/compare_prompts.yaml`: 3 planning, 3 answering from supplied text, and 4 claim checks (2 supported, 2 not). Score structured replies, correct source choice and claim labels in code. Compare one Flash-Lite model with the two largest Groq text models on offer.
- [ ] **Step 8: Record** confirmed limits, scores and the chosen models in `docs/decisions/001-models-and-quotas.md`. Commit as `feat: connect AI and search providers`.

### Task 3: Download and read the dump

**Files:**
- Create: `src/travel_agent/ingest/download.py`, `dump.py`
- Test: `tests/ingest/test_download.py`, `test_dump.py`, `tests/fixtures/mini_dump.xml.bz2`, `mini_page_props.sql.gz`

**Interfaces:**
- Produces:
  - `download(url: str, dest: Path, client: httpx.Client) -> Path`
  - `class RawPage(BaseModel)`: `page_id: int`, `title: str`, `revision_id: int`, `revised_at: datetime`, `redirect_to: str | None`, `wikitext: str`
  - `iter_pages(path: Path) -> Iterator[RawPage]` (articles only, streamed)
  - `read_wikidata_ids(path: Path) -> dict[int, str]` (page ID to Q-number)

- [ ] **Step 1: Write the failing tests**

```python
def test_interrupted_download_resumes(server, tmp_path):
    (tmp_path / "f.bz2.part").write_bytes(server.body[:100])
    download(server.url, tmp_path / "f.bz2", server.client)
    assert (tmp_path / "f.bz2").read_bytes() == server.body
    assert server.last_request.headers["Range"] == "bytes=100-"


def test_wrong_size_is_not_accepted(truncating_server, tmp_path):
    with pytest.raises(DownloadError):
        download(truncating_server.url, tmp_path / "f.bz2", truncating_server.client)
    assert not (tmp_path / "f.bz2").exists()


def test_reads_articles_and_redirects_only(mini_dump):
    pages = {p.title: p for p in iter_pages(mini_dump)}
    assert set(pages) == {"Kyoto", "Bangalore"}  # talk page skipped
    assert pages["Bangalore"].redirect_to == "Bengaluru"
    assert pages["Kyoto"].revision_id == 1001


def test_reads_wikidata_ids(mini_page_props):
    assert read_wikidata_ids(mini_page_props) == {18579: "Q34600"}
```

- [ ] **Step 2: Run** the two test files. Expected: FAIL.
- [ ] **Step 3: Implement.** Download to `.part`, check the size, then rename. If the server ignores the range request, start again. Stream the XML with `iterparse`, clearing elements as they are read.
- [ ] **Step 4: Run the tests again.** Expected: PASS.
- [ ] **Step 5: Add `tra download`** for `enwikivoyage-latest-pages-articles.xml.bz2` and `enwikivoyage-latest-page_props.sql.gz` from `https://dumps.wikimedia.org/enwikivoyage/latest/`. Save the `Last-Modified` date beside each file. Run it. Expected: both files in `D:\travel-agent-data\raw`.
- [ ] **Step 6: Commit** as `feat: download and read the Wikivoyage dump`.

### Task 4: Turn guides into structured data

**Files:**
- Create: `src/travel_agent/models.py`, `src/travel_agent/ingest/wikitext.py`
- Test: `tests/ingest/test_wikitext.py`, `tests/fixtures/kyoto_higashiyama.wiki`

**Interfaces:**
- Consumes: `RawPage`
- Produces: `parse_guide(page: RawPage) -> ParsedGuide`
  - `ParsedGuide`: `page_id`, `title`, `revision_id`, `revised_at`, `kind: str | None`, `quality: str | None`, `parent: str | None`, `lat: float | None`, `lon: float | None`, `is_disambiguation: bool`, `sections: list[Section]`, `listings: list[Listing]`
  - `Section`: `heading`, `path: str` (for example `Get in > By train`), `position: int`, `text`
  - `Listing`: `kind`, `name`, `section_path`, `description`, `address`, `hours`, `price`, `lat`, `lon`, `url`, `phone`, `wikidata_id`, `last_edited: date | None`
  - `kind` is one of `country`, `region`, `city`, `district`, `park`, `airport`, `other`

- [ ] **Step 1: Write the failing tests**

```python
def test_reads_place_details(guide):
    g = guide("{{Geo|35.01|135.78}}\n{{ispartof|Kyoto}}\n{{usabledistrict}}")
    assert (g.lat, g.lon, g.parent) == (35.01, 135.78, "Kyoto")
    assert (g.kind, g.quality) == ("district", "usable")


def test_keeps_listing_details_and_age(higashiyama):
    temple = next(l for l in higashiyama.listings if l.name == "Kiyomizu Temple")
    assert temple.kind == "see"
    assert temple.price == "¥400 adults, ¥200 children 6–15 years"
    assert temple.last_edited == date(2020, 8, 19)


@pytest.mark.parametrize("value", ["", "soon", "2020-13-45"])
def test_bad_edit_date_is_unknown_but_listing_is_kept(guide, value):
    g = guide("==See==\n{{see|name=A|price=about 5|lastedit=%s}}" % value)
    assert g.listings[0].last_edited is None
    assert g.listings[0].price == "about 5"


def test_text_is_clean_and_keeps_link_words(guide):
    g = guide("==Get in==\n===By train===\nTake the '''[[Shinkansen|bullet train]]'''.<ref>x</ref>")
    assert g.sections[0].path == "Get in > By train"
    assert g.sections[0].text == "Take the bullet train."


def test_impossible_coordinates_are_dropped(guide):
    assert guide("{{geo|135.7|35.0}}").lat is None


def test_disambiguation_is_flagged(guide):
    assert guide("'''Krabi''' may mean:\n{{disamb}}").is_disambiguation
```

- [ ] **Step 2: Run** `uv run pytest tests/ingest/test_wikitext.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement with mwparserfromhell.** Match template names without regard to case. Remove images, tables and footnotes from section text. Listing text also stays in its section as `Name: description`, so search can find it. Text before the first heading gets the path `Overview`.
- [ ] **Step 4: Run the tests again.** Expected: PASS.
- [ ] **Step 5: Commit** as `feat: parse travel guides`.

### Task 5: Assign countries and save guides

**Files:**
- Create: `config/countries.yaml`, `src/travel_agent/store.py`, `src/travel_agent/ingest/geography.py`, `pipeline.py`
- Test: `tests/ingest/test_geography.py`, `tests/test_store.py`

**Interfaces:**
- Consumes: `ParsedGuide`, `iter_pages`, `read_wikidata_ids`
- Produces:
  - `resolve_title(title: str, redirects: dict[str, str]) -> str`
  - `assign_countries(parents: dict[str, str | None], redirects: dict[str, str], countries: set[str]) -> Assignment`, where `Assignment` has `country_of: dict[str, str]` and `problems: dict[str, str]` (title to `missing_parent`, `loop` or `no_country`)
  - `Store(path: Path)` with `replace_guides(country: str, guides: list[StoredGuide]) -> None`, `get_place(title: str) -> PlaceProfile | None`, `list_places(country: str) -> list[PlaceSummary]`
  - `StoredGuide`: a `ParsedGuide` with `country`, `wikidata_id`, `featured: bool` and `source_url`
  - `PlaceProfile`: the stored guide with `facts` and `climate`
  - Tables: `places`, `sections`, `listings`, `country_facts`, `climate_months`, `ingest_runs`

- [ ] **Step 1: Create `config/countries.yaml`**

```yaml
Japan:    [Tokyo, Kyoto, Osaka, Hiroshima, Nara, Sapporo, Fukuoka, Kanazawa, Nikko, Hakone]
Thailand: [Bangkok, Chiang Mai, Phuket, Krabi Town, Ayutthaya, Chiang Rai, Ko Samui, Sukhothai, Hua Hin, Kanchanaburi]
India:    [Delhi, Mumbai, Jaipur, Agra, Varanasi, Goa, Udaipur, Bengaluru, Kochi, Leh]
```

- [ ] **Step 2: Write the failing tests**

```python
def test_follows_parents_and_redirects_to_country():
    a = assign_countries(
        {
            "Kyoto/Higashiyama": "Kyoto",
            "Kyoto": "Kansai region",
            "Kansai": "Japan",
            "Japan": "East Asia",
        },
        {"Kansai region": "Kansai"},
        {"Japan"},
    )
    assert a.country_of == {t: "Japan" for t in ("Kyoto/Higashiyama", "Kyoto", "Kansai", "Japan")}


def test_bad_parent_links_are_reported_not_guessed():
    a = assign_countries({"A": "B", "B": "A", "C": "Nowhere", "D": None}, {}, {"Japan"})
    assert a.country_of == {}
    assert a.problems == {"A": "loop", "B": "loop", "C": "missing_parent", "D": "no_country"}


def test_featured_disambiguation_page_stops_with_clear_message(pipeline_with_krabi_disambiguation):
    with pytest.raises(ConfigError, match="Krabi.*not a destination guide"):
        pipeline_with_krabi_disambiguation.run("Thailand")


def test_saving_twice_creates_no_duplicates(store, kyoto):
    store.replace_guides("Japan", [kyoto])
    store.replace_guides("Japan", [kyoto])
    assert len(store.list_places("Japan")) == 1
    assert len(store.get_place("Kyoto").sections) == len(kyoto.sections)


def test_failed_save_keeps_previous_data(store, kyoto, broken_guide):
    store.replace_guides("Japan", [kyoto])
    with pytest.raises(Exception):
        store.replace_guides("Japan", [broken_guide])
    assert store.get_place("Kyoto") is not None
```

- [ ] **Step 3: Run** both test files. Expected: FAIL.
- [ ] **Step 4: Implement.** Save each country in one transaction. `source_url` is a permanent link: `https://en.wikivoyage.org/w/index.php?title=<title>&oldid=<revision_id>`. Guides with a parent problem are logged in `ingest_runs`.
- [ ] **Step 5: Run the tests again.** Expected: PASS.
- [ ] **Step 6: Add `tra ingest guides --country <name>` (repeatable, default all three) and run it.** Expected: all 30 featured places are found, with a count of guides and problems for each country.
- [ ] **Step 7: Commit** as `feat: assign guides to countries and save them`.

### Task 6: Country facts

**Files:**
- Create: `src/travel_agent/ingest/facts.py`
- Modify: `store.py`, `cli.py`
- Test: `tests/ingest/test_facts.py`, `tests/fixtures/wikidata_japan.json`

**Interfaces:**
- Consumes: `Store`, country Wikidata IDs
- Produces: `extract_facts(entity: dict, labels: dict[str, str]) -> list[CountryFact]`; `Store.replace_facts(country: str, facts: list[CountryFact]) -> None`
  - `CountryFact`: `name`, `value`, `note: str | None`, `source_url`, `retrieved_at`
  - Names and properties: `capital` P36, `currency` P38, `official_language` P37, `time_zone` P421, `plug_type` P2853, `voltage` P2884, `emergency_number` P2852, `driving_side` P1622, `calling_code` P474

- [ ] **Step 1: Write the failing tests**

```python
def test_former_values_are_excluded(japan_entity, labels):
    capitals = [f.value for f in extract_facts(japan_entity, labels) if f.name == "capital"]
    assert capitals == ["Tokyo"]


def test_preferred_values_replace_normal_ones(entity_with_ranks, labels):
    assert [f.value for f in extract_facts(entity_with_ranks, labels)] == ["preferred"]


def test_emergency_numbers_say_what_they_are_for(japan_entity, labels):
    notes = {
        f.value: f.note for f in extract_facts(japan_entity, labels) if f.name == "emergency_number"
    }
    assert len(notes) == 3 and all(notes.values())


def test_missing_property_creates_no_fact(labels):
    assert extract_facts({"claims": {}}, labels) == []
```

- [ ] **Step 2: Run** the test file. Expected: FAIL.
- [ ] **Step 3: Implement.** Drop deprecated values and any with an end date (P582). If preferred values exist, use only those. The note comes from qualifier P366 ("has use") when present. Fetch English labels in batches of up to 50.
- [ ] **Step 4: Run the tests again.** Expected: PASS.
- [ ] **Step 5: Add and run `tra ingest facts`.** Expected: facts for all three countries, with any missing ones listed.
- [ ] **Step 6: Check by hand.** Compare every emergency number with an official government source. Put corrections, with their source link, in `config/fact_overrides.yaml`; these replace the Wikidata value.
- [ ] **Step 7: Commit** as `feat: add country facts`.

### Task 7: Monthly climate

**Files:**
- Create: `src/travel_agent/ingest/climate.py`
- Modify: `store.py`, `cli.py`
- Test: `tests/ingest/test_climate.py`

**Interfaces:**
- Consumes: `Store`
- Produces:
  - `monthly_climate(daily: DailyWeather) -> list[ClimateMonth]`
  - `ClimateMonth`: `month: int`, `avg_high_c`, `avg_low_c`, `avg_rain_mm`, `avg_rainy_days`, `years: int`
  - `ensure_climate(place: str, store: Store, client: httpx.Client) -> list[ClimateMonth]` (uses saved data when available; later phases call this for other places)

- [ ] **Step 1: Write the failing tests**

```python
def test_rain_is_totalled_per_month_then_averaged():
    # January: 31 days of 2 mm in 2016, then 31 dry days in 2017
    jan = monthly_climate(january_weather(rain={2016: 2.0, 2017: 0.0}, high=10, low=0))[0]
    assert (jan.avg_rain_mm, jan.avg_rainy_days, jan.years) == (31.0, 15.5, 2)
    assert (jan.avg_high_c, jan.avg_low_c) == (10, 0)


def test_rainy_day_starts_at_one_millimetre():
    assert monthly_climate(january_weather(rain={2016: 0.9}))[0].avg_rainy_days == 0
    assert monthly_climate(january_weather(rain={2016: 1.0}))[0].avg_rainy_days == 31


def test_year_with_over_ten_percent_missing_days_is_left_out():
    weather = january_weather(rain={2016: 2.0, 2017: 2.0}, missing_days={2017: 4})
    assert monthly_climate(weather)[0].years == 1


def test_saved_climate_makes_no_request(store_with_kyoto_climate, failing_client):
    assert len(ensure_climate("Kyoto", store_with_kyoto_climate, failing_client)) == 12


def test_rate_limit_stops_cleanly_and_next_run_continues(store, rate_limited_after_one):
    first = ingest_climate(["Kyoto", "Osaka"], store, rate_limited_after_one)
    assert (first.saved, first.remaining) == (["Kyoto"], ["Osaka"])
    assert store.get_place("Osaka").climate == []
```

- [ ] **Step 2: Run** the test file. Expected: FAIL.
- [ ] **Step 3: Implement,** including `ingest_climate(places, store, client) -> ClimateRun` with `saved` and `remaining`. Request `temperature_2m_max`, `temperature_2m_min` and `precipitation_sum` from `https://archive-api.open-meteo.com/v1/archive`, for 2016-01-01 to 2025-12-31 with `timezone=auto`. Allow 1 request every 4 minutes, because each is estimated to count as about 260 calls against limits of 5,000 an hour and 10,000 a day. Stop after 35 places in a day. Save all 12 months of a place together.
- [ ] **Step 4: Run the tests again.** Expected: PASS.
- [ ] **Step 5: Add `tra ingest climate` and run it in the background.** Expected: 30 of 30 featured places, in about 2 hours. If rate-limited, run the same command later to continue.
- [ ] **Step 6: Commit** as `feat: add monthly climate`.

### Task 8: Place profiles, coverage report and accuracy check

**Files:**
- Create: `src/travel_agent/reports/coverage.py`
- Modify: `cli.py`, `README.md`
- Test: `tests/reports/test_coverage.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: `Store.get_place`, `Store.list_places`
- Produces: `assess(place: PlaceProfile, today: date) -> PlaceCoverage` with `level: Literal["good", "partial", "limited"]`, `missing: list[str]`, `old_listings: int`, `undated_listings: int`; commands `tra show <place>`, `tra coverage`, `tra spot-check`

- [ ] **Step 1: Write the failing tests**

```python
def test_levels(profile):
    assert assess(profile(words=200), TODAY).level == "limited"
    assert assess(profile(words=3000, without=["Eat", "Sleep", "Get in"]), TODAY).level == "partial"
    assert assess(profile(words=3000), TODAY).level == "good"


def test_old_and_undated_listings_are_counted_separately(profile):
    c = assess(profile(listing_dates=[date(2020, 8, 19), date(2026, 6, 1), None]), TODAY)
    assert (c.old_listings, c.undated_listings) == (1, 1)


def test_show_unknown_place_suggests_matches(cli):
    result = cli("show", "Kyotto")
    assert result.exit_code == 1 and "Kyoto" in result.output


def test_show_prints_gaps_and_sources(cli):
    out = cli("show", "Kyoto").output
    assert "oldid=" in out and "Not available" in out
```

- [ ] **Step 2: Run** both test files. Expected: FAIL.
- [ ] **Step 3: Implement.** Expected sections are Understand, Get in, Get around, See, Do, Buy, Eat, Drink and Sleep. Under 300 words is `limited`; two or more missing sections is `partial`; otherwise `good`. A listing older than 3 years is old. For a city split into districts, include its districts' sections when looking for gaps.
- [ ] **Step 4: Run** `uv run pytest` and `uv run ruff check .`. Expected: all pass.
- [ ] **Step 5: Generate the report.** `tra coverage` writes `docs/reports/phase-1-coverage.md`: places, levels, gaps, listing ages and parent-link problems for each country.
- [ ] **Step 6: Check accuracy.** `tra spot-check` writes 30 randomly chosen stored values (10 per country, fixed seed) to `docs/reports/phase-1-spot-check.md`, each with its source link. Compare every one with its source and record the result. Fix any parsing fault, add a test for it, and draw a new sample. Phase 1 needs 30 out of 30.
- [ ] **Step 7: Finish the README** with the purpose, setup, commands, and credits for Wikivoyage (CC BY-SA 4.0), Open-Meteo (CC BY 4.0) and Wikidata (CC0).
- [ ] **Step 8: Commit** as `feat: add place profiles and coverage report`.

---

## Phase 1 is finished when

- `tra show Kyoto`, `tra show Phuket` and `tra show Jaipur` print full profiles with sources and visible gaps.
- All guides in the three countries are stored, and the coverage report lists any problems.
- All 30 featured places have climate data.
- The spot check is 30 out of 30.
- Models and quotas are confirmed and written down.
- All tests and ruff pass.

Search, answers and the agent come in Phases 2 and 3.
