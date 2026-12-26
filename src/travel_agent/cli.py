"""The `tra` command."""

import json
import sys
import time
from calendar import month_abbr
from datetime import date, datetime
from difflib import get_close_matches
from itertools import zip_longest
from pathlib import Path
from typing import Annotated

import httpx
import typer
import uvicorn
import yaml

from travel_agent.api import create_app
from travel_agent.config import PROJECT_ROOT, get_settings
from travel_agent.ingest.climate import (
    ClimateUnavailable,
    RateLimited,
    ensure_climate,
    ingest_climate,
)
from travel_agent.ingest.download import DownloadError, download
from travel_agent.ingest.dump import iter_pages, read_wikidata_ids
from travel_agent.ingest.facts import PROPERTIES, FactsUnavailable, apply_overrides, fetch_facts
from travel_agent.ingest.pipeline import (
    ConfigError,
    build_basic,
    build_guides,
    load_countries,
    load_parent_overrides,
)
from travel_agent.providers.check import check_keys, load_cases, run_case
from travel_agent.providers.llm import (
    CloudflareClient,
    GeminiClient,
    GroqClient,
    ProviderError,
    TwoHosts,
)
from travel_agent.providers.search import search_web
from travel_agent.reports.coverage import (
    assess,
    coverage_report,
    district_sections,
    sample_values,
    spot_check_sheet,
)
from travel_agent.store import Store

app = typer.Typer(help="TrueRoam, a travel research agent", no_args_is_help=True)
ingest = typer.Typer(help="Load source data into the database", no_args_is_help=True)
app.add_typer(ingest, name="ingest")
COUNTRIES_FILE = PROJECT_ROOT / "config" / "countries.yaml"
REPORTS_DIR = PROJECT_ROOT / "docs" / "reports"
OVERRIDES_FILE = PROJECT_ROOT / "config" / "fact_overrides.yaml"
PARENTS_FILE = PROJECT_ROOT / "config" / "parent_overrides.yaml"
CLIMATE_POINTS_FILE = PROJECT_ROOT / "config" / "climate_points.yaml"
QUESTIONS_FILE = PROJECT_ROOT / "evals" / "dev_questions.yaml"
HARD_FILE = PROJECT_ROOT / "evals" / "hard_questions.yaml"
TEST_FILE = PROJECT_ROOT / "evals" / "test_questions.yaml"
COUNTRY_FILE = PROJECT_ROOT / "evals" / "country_checks.yaml"
FINAL_FILE = PROJECT_ROOT / "evals" / "final_questions.yaml"
SITES_FILE = PROJECT_ROOT / "config" / "official_sites.yaml"
CLAIMS_FILE = PROJECT_ROOT / "evals" / "claim_checks.yaml"
SAMPLED_FILE = PROJECT_ROOT / "evals" / "final_claims.yaml"
MARKS_NEEDED = 30  # the owner's, before an AI judge may be used
ATTACKS_FILE = PROJECT_ROOT / "evals" / "attack_cases.yaml"
DEMO_FILE = PROJECT_ROOT / "evals" / "demo_questions.yaml"
PRIVACY = (
    "Your question and the sources found are sent to Google Gemini, Groq, Cloudflare and Tavily."
)
SYSTEMS = ("agent", "baseline")
AGENT_BACKUP = "gemini-3.8-flash"  # slow, and only 20 requests a day
# Claims are checked by another company's model (decision 001). Task 3 of Phase 4 compares them.
CHECKER = "openai/gpt-oss-120b"
CHECKER_BACKUP = "qwen/qwen3.8-27b"
GUIDE_CHECKER = "gemini-3.1-flash-lite"  # has its own daily limit, larger than Groq's
NO_CLIMATE = "climate_unavailable"
WRITTEN_AHEAD = 3  # places of each country, in list order; the rest are written when opened
CountryOption = Annotated[list[str] | None, typer.Option("--country", help="Default: all")]


def chosen_countries(names: list[str] | None) -> dict[str, list[str]]:
    configured = load_countries(COUNTRIES_FILE)
    unknown = set(names or []) - set(configured)
    if unknown:
        typer.echo(f"Not in config/countries.yaml: {', '.join(sorted(unknown))}", err=True)
        raise typer.Exit(1)
    return {c: p for c, p in configured.items() if not names or c in names}


def in_list_order(countries: dict[str, list[str]]) -> tuple[list[str], list[str]]:
    """The first places of every country, then all the others."""
    ahead = [p for places in countries.values() for p in places[:WRITTEN_AHEAD]]
    return ahead, [p for places in countries.values() for p in places[WRITTEN_AHEAD:]]


# Windows terminals may default to an encoding that cannot print place names.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8")


@app.callback()
def main() -> None:
    """Build and inspect the travel database."""


DUMP_URL = "https://dumps.wikimedia.org/enwikivoyage/latest/"
ARTICLES = "enwikivoyage-latest-pages-articles.xml.bz2"
PAGE_PROPS = "enwikivoyage-latest-page_props.sql.gz"


@app.command("download")
def download_dump(
    refresh: Annotated[
        bool, typer.Option("--refresh", help="Replace files that have a newer version")
    ] = False,
) -> None:
    """Download the Wikivoyage dump (about 135 MB). Safe to stop and run again."""
    raw = get_settings().raw_dir
    with httpx.Client(timeout=120) as client:
        for name in (PAGE_PROPS, ARTICLES):
            typer.echo(f"Downloading {name} ...")
            try:
                path = download(DUMP_URL + name, raw / name, client, refresh=refresh)
            except DownloadError as error:
                typer.echo(str(error), err=True)
                raise typer.Exit(1) from None
            typer.echo(f"  ready: {path} ({path.stat().st_size:,} bytes)")


@app.command("check-keys")
def check_keys_command() -> None:
    """Check each API key with one tiny request. Never prints a key."""
    rows = check_keys(get_settings())
    for row in rows:
        typer.echo(f"{row.provider:<8} {row.status:<8} {row.detail}")
        if row.models:
            typer.echo(f"         models: {', '.join(row.models)}")
    if any(row.status != "ok" for row in rows):
        raise typer.Exit(1)


@app.command("compare-models")
def compare_models_command(
    gemini: Annotated[list[str] | None, typer.Option(help="Gemini model")] = None,
    groq: Annotated[list[str] | None, typer.Option(help="Groq model")] = None,
    pause: Annotated[float, typer.Option(help="Seconds between requests")] = 7,
) -> None:
    """Run ten fixed cases on each model named. Uses ten requests or more per model."""
    settings = get_settings()
    clients = []
    for names, key, make in (
        (gemini, settings.gemini_api_key, GeminiClient),
        (groq, settings.groq_api_key, GroqClient),
    ):
        if names and key is None:
            typer.echo("A key is missing. Run `tra check-keys`.", err=True)
            raise typer.Exit(1)
        clients += [make(key.get_secret_value(), name) for name in names or []]
    for client in clients:
        typer.echo(f"\n{client.provider} {client.model}")
        results = []
        for case in load_cases():
            try:
                results.append(run_case(client, case))
            except ProviderError as error:
                typer.echo(f"  stopped: {error}")
                break
            mark = "pass" if results[-1].correct else "FAIL"
            typer.echo(f"  {mark}  {case.id:<24} {results[-1].note}")
            time.sleep(pause)
        if results:
            correct = sum(r.correct for r in results)
            average = sum(r.latency_ms for r in results) // len(results)
            tokens = sum(r.tokens for r in results)
            typer.echo(f"  {correct}/{len(results)} correct, {average} ms average, {tokens} tokens")


@ingest.command("guides")
def ingest_guides(country: CountryOption = None) -> None:
    """Read the dump and save every guide in the chosen countries."""
    raw = get_settings().raw_dir
    if not (raw / ARTICLES).exists() or not (raw / PAGE_PROPS).exists():
        typer.echo("The dump is missing. Run `tra download` first.", err=True)
        raise typer.Exit(1)
    countries = chosen_countries(country)
    typer.echo("Reading the dump (about a minute) ...")
    try:
        result = build_guides(
            countries,
            iter_pages(raw / ARTICLES),
            read_wikidata_ids(raw / PAGE_PROPS),
            load_parent_overrides(PARENTS_FILE),
        )
    except ConfigError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(1) from None
    broken = {t: p for t, p in result.problems.items() if p != "no_country"}
    version = (raw / f"{ARTICLES}.date").read_text()
    with Store(get_settings().db_path) as store:
        for name, guides in result.guides.items():
            store.replace_guides(name, guides)
            featured = sum(g.featured for g in guides)
            listings = sum(len(g.listings) for g in guides)
            linked = sum(g.wikidata_id is not None for g in guides)
            typer.echo(
                f"{name}: {len(guides)} guides ({linked} with a Wikidata ID), {listings} listings, "
                f"{featured}/{len(countries[name])} featured"
            )
        counts = {name: len(guides) for name, guides in result.guides.items()}
        store.record_run("guides", version, {"guides": counts, "parent_problems": broken})
    typer.echo(f"Guides anywhere with a broken parent link: {len(broken)}")


@ingest.command("facts")
def ingest_facts(country: CountryOption = None) -> None:
    """Save current country facts from Wikidata, plus our hand-checked corrections."""
    overrides = yaml.safe_load(OVERRIDES_FILE.read_text(encoding="utf-8")) or {}
    with Store(get_settings().db_path) as store, httpx.Client(timeout=60) as client:
        ids = {}
        for name in chosen_countries(country):
            place = store.get_place(name)
            if place is None or place.wikidata_id is None:
                typer.echo(f"{name} is not loaded. Run `tra ingest guides` first.", err=True)
                raise typer.Exit(1)
            ids[name] = place.wikidata_id
        try:
            found = fetch_facts(list(ids.values()), client)
        except httpx.HTTPError as error:
            typer.echo(f"Wikidata did not respond ({type(error).__name__}).", err=True)
            raise typer.Exit(1) from None
        except FactsUnavailable as error:
            typer.echo(str(error), err=True)
            raise typer.Exit(1) from None
        for name, wikidata_id in ids.items():
            facts = apply_overrides(found[wikidata_id], overrides.get(name, []))
            store.replace_facts(name, facts)
            typer.echo(f"\n{name}")
            for fact in facts:
                typer.echo(
                    f"  {fact.name}: {fact.value}" + (f" ({fact.note})" if fact.note else "")
                )
            missing = set(PROPERTIES) - {fact.name for fact in facts}
            if missing:
                typer.echo(f"  Not available: {', '.join(sorted(missing))}")


@ingest.command("basic")
def ingest_basic() -> None:
    """Save the guide and facts of every country not in config/countries.yaml, without places."""
    raw = get_settings().raw_dir
    typer.echo("Reading the dump (about a minute) ...")
    guides = build_basic(
        iter_pages(raw / ARTICLES),
        read_wikidata_ids(raw / PAGE_PROPS),
        chosen_countries(None),
        load_parent_overrides(PARENTS_FILE),
    )
    with Store(get_settings().db_path) as store, httpx.Client(timeout=60) as client:
        for guide in guides:
            store.replace_guides(guide.country, [guide])
        typer.echo(f"{len(guides)} countries and territories saved.")
        try:
            found = fetch_facts([g.wikidata_id for g in guides if g.wikidata_id], client)
        except (httpx.HTTPError, FactsUnavailable) as error:
            typer.echo(f"No new facts: {error}", err=True)
            raise typer.Exit(1) from None
        overrides = yaml.safe_load(OVERRIDES_FILE.read_text(encoding="utf-8")) or {}
        for guide in guides:
            facts = found.get(guide.wikidata_id, [])
            # A wrong emergency number is dangerous, so only numbers checked by hand are saved.
            safe = [f for f in facts if f.name != "emergency_number"]
            checked = apply_overrides(safe, overrides.get(guide.country, []))
            store.replace_facts(guide.country, checked)
        without = [g.title for g in guides if not store.get_facts(g.country)]
    typer.echo(f"Without facts: {', '.join(without) or 'none'}")


@ingest.command("climate")
def ingest_climate_command(country: CountryOption = None) -> None:
    """Save monthly climate for the first 3 places of each country, about 4 minutes each."""
    with Store(get_settings().db_path) as store, httpx.Client(timeout=120) as client:
        ahead, _ = in_list_order(chosen_countries(country))  # the rest get it when opened
        featured = [p for p in ahead if store.get_place(p)]
        if not featured:
            typer.echo("No places are loaded. Run `tra ingest guides` first.", err=True)
            raise typer.Exit(1)
        points = yaml.safe_load(CLIMATE_POINTS_FILE.read_text(encoding="utf-8")) or {}
        run = ingest_climate(featured, store, client, points=points)
        known = (store.last_run(NO_CLIMATE) or ("", {}))[1]  # write-guides does not wait for these
        store.record_run(NO_CLIMATE, "", known | run.unavailable)
    for place, reason in run.unavailable.items():
        typer.echo(f"Not available: {place} ({reason})")
    done = len(featured) - len(run.remaining) - len(run.unavailable)
    typer.echo(f"{done} of {len(featured)} places have climate data.")
    if run.remaining:
        typer.echo(f"{run.stopped} Run the same command later to continue.")
        raise typer.Exit(1)


@app.command("show")
def show(place: str) -> None:
    """Print everything stored about a place, with its sources and gaps."""
    with Store(get_settings().db_path) as store:
        profile = store.get_place(place)
        if profile is None:
            titles = [p.title for c in chosen_countries(None) for p in store.list_places(c)]
            by_lower = {t.lower(): t for t in titles}
            close = [by_lower[m] for m in get_close_matches(place.lower(), by_lower, n=5)]
            hint = f" Did you mean: {', '.join(close)}?" if close else ""
            typer.echo(f"No guide is stored for {place}.{hint}", err=True)
            raise typer.Exit(1)
        districts = [
            store.get_place(p.title)
            for p in store.list_places(profile.country)
            if p.title.startswith(f"{profile.title}/")
        ]
    in_districts = district_sections(districts).get(profile.title, ())
    coverage = assess(profile, date.today(), in_districts)
    typer.echo(f"{profile.title}, {profile.country} ({profile.kind}, {coverage.level} coverage)")
    typer.echo(f"Source: {profile.source_url}")
    typer.echo(f"Version date: {profile.revised_at:%Y-%m-%d}")
    typer.echo(f"Missing sections: {', '.join(coverage.missing) or 'None'}")

    typer.echo("\nCountry facts" + ("" if profile.facts else ": Not available"))
    for fact in profile.facts:
        note = f" ({fact.note})" if fact.note else ""
        typer.echo(f"  {fact.name}: {fact.value}{note}  [{fact.source_url}]")

    typer.echo("\nClimate" + ("" if profile.climate else ": Not available"))
    if source := profile.climate_source:
        years = min(m.years for m in profile.climate)
        typer.echo(
            f"  Average of at least {years} years, {source.first_day} to {source.last_day}. "
            f"Open-Meteo, retrieved {source.retrieved_at:%Y-%m-%d}."
        )
    for m in profile.climate:
        typer.echo(
            f"  {month_abbr[m.month]}  {m.avg_low_c:5.1f} to {m.avg_high_c:4.1f} °C  "
            f"{m.avg_rain_mm:6.1f} mm  {m.avg_rainy_days:4.1f} rainy days"
        )

    typer.echo("\nGuide")
    for section in profile.sections:
        text = " ".join(section.text.split())
        typer.echo(f"  [{section.path}] {text[:160]}{'...' if len(text) > 160 else ''}")

    typer.echo(f"\nListings with prices ({len(profile.listings)} listings in total)")
    for listing in [x for x in profile.listings if x.price][:15]:
        edited = listing.last_edited or "date unknown"
        other = f" ({listing.other_name})" if listing.other_name else ""
        typer.echo(f"  {listing.name}{other}: {listing.price} (listing last edited {edited})")
        if listing.directions:
            typer.echo(f"    Directions: {listing.directions}")


@app.command("index")
def index_command() -> None:
    """Build the search index. The first run downloads a 134 MB model."""
    import torch

    from travel_agent.retrieval.index import IndexNotReady, build_index
    from travel_agent.retrieval.models import LocalEmbedder

    settings, started = get_settings(), time.perf_counter()
    embedder = LocalEmbedder(settings)
    with Store(settings.db_path) as store:
        try:
            count = build_index(store, store.countries(), embedder, settings.index_dir)
        except IndexNotReady as error:
            typer.echo(str(error), err=True)
            raise typer.Exit(1) from None
    typer.echo(f"{count:,} passages indexed in {time.perf_counter() - started:.0f} seconds.")
    typer.echo(f"Longer than the model can read, so partly ignored: {embedder.cut:,}")
    if torch.cuda.is_available():
        typer.echo(f"Most GPU memory used: {torch.cuda.max_memory_reserved() / 1e9:.1f} GB")


def open_index(store: Store):
    from travel_agent.retrieval.index import GuideIndex, IndexNotReady
    from travel_agent.retrieval.models import LocalEmbedder, LocalReranker

    settings = get_settings()
    try:
        return GuideIndex(
            settings.index_dir, store, LocalEmbedder(settings), LocalReranker(settings)
        )
    except IndexNotReady as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(1) from None


def checked_questions(store: Store, *files: Path):
    """The development questions by default, if every expected passage is in the database."""
    from travel_agent.evals.questions import check_gold, load_questions

    questions = [q for file in files or [QUESTIONS_FILE] for q in load_questions(file)]
    if problems := check_gold(questions, store):
        typer.echo("\n".join(problems), err=True)
        raise typer.Exit(1)
    return questions


@app.command("eval-search")
def eval_search() -> None:
    """Score all four kinds of search on the development questions."""
    from travel_agent.evals.search_eval import score_search, search_report
    from travel_agent.retrieval.index import MODES

    with Store(get_settings().db_path) as store:
        questions, index = checked_questions(store), open_index(store)
        index.search("warm up")  # so loading the models is not timed
        scores = [score_search(index, questions, mode) for mode in MODES]
    asked = sum(bool(q.gold) for q in questions)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORTS_DIR / "phase-2-search.md"
    text = search_report(scores, asked, index.info.passages, date.today())
    path.write_text(text, encoding="utf-8", newline="\n")
    typer.echo(f"{text}\nWritten: {path}")


def baseline_parts(store: Store) -> dict:
    from travel_agent.baseline import WRITER

    settings = get_settings()
    if settings.gemini_api_key is None or settings.tavily_api_key is None:
        typer.echo("A key is missing. Run `tra check-keys`.", err=True)
        raise typer.Exit(1)
    tavily = settings.tavily_api_key.get_secret_value()
    return {
        "index": open_index(store),
        "store": store,
        "client": GeminiClient(settings.gemini_api_key.get_secret_value(), WRITER),
        "web": lambda question: search_web(tavily, question),
    }


@app.command("ask-baseline")
def ask_baseline(question: str) -> None:
    """Answer with simple RAG. Uses one Gemini request and one Tavily credit."""
    from travel_agent.baseline import answer

    with Store(get_settings().db_path) as store:
        try:
            result = answer(question, **baseline_parts(store))
        except ProviderError as error:
            typer.echo(str(error), err=True)
            raise typer.Exit(1) from None
    if result.reply.declined:
        typer.echo("The evidence does not fully answer this question.\n")
    typer.echo(result.reply.answer)
    if result.web_failed:
        typer.echo("\nThe web search failed, so current facts were not checked.")
    typer.echo("\nSources")
    for number in sorted(set(result.reply.citations)):
        if 1 <= number <= len(result.evidence):
            e = result.evidence[number - 1]
            typer.echo(f"  [{number}] {e.title} ({e.date_note})")
            typer.echo(f"      {e.source_url}")
    typer.echo(f"\n{result.model}, {result.tokens:,} tokens, {result.latency_ms / 1000:.1f} s")


def checking_client(groq_key: str):
    """Groq, and Cloudflare with the same model while Groq is at its limit, if its keys are set."""
    settings, groq_client = get_settings(), GroqClient(groq_key, CHECKER)
    account, token = settings.cloudflare_account_id, settings.cloudflare_api_token
    if not (account and token):
        return groq_client
    keys = (account.get_secret_value(), token.get_secret_value())
    return TwoHosts(groq_client, CloudflareClient(*keys, f"@cf/{CHECKER}"))


def agent_parts(store: Store, scored: bool = False):
    """Scored runs have no backup model, and pause when a service is out."""
    from travel_agent.agent.graph import AgentParts
    from travel_agent.baseline import WRITER

    settings = get_settings()
    keys = (settings.gemini_api_key, settings.tavily_api_key, settings.groq_api_key)
    if None in keys:
        typer.echo("A key is missing. Run `tra check-keys`.", err=True)
        raise typer.Exit(1)
    gemini, tavily, groq_key = (key.get_secret_value() for key in keys)
    return AgentParts(
        index=open_index(store),
        store=store,
        client=GeminiClient(gemini, WRITER),
        backup=None if scored else GeminiClient(gemini, AGENT_BACKUP),
        web=lambda query, domains: search_web(tavily, query, include_domains=domains),
        official=yaml.safe_load(SITES_FILE.read_text(encoding="utf-8")),
        today=date.today(),
        strict=scored,
        sleep=time.sleep,
        checker=checking_client(groq_key),
        checker_backup=None if scored else GroqClient(groq_key, CHECKER_BACKUP),
    )


@app.command("ask")
def ask_command(
    question: str,
    trace: Annotated[bool, typer.Option("--trace", help="Show how the answer was made.")] = False,
) -> None:
    """Answer with the research agent. Uses 1 to 8 AI requests and 0 to 4 web searches."""
    from travel_agent.agent import graph

    typer.echo(PRIVACY)
    with Store(get_settings().db_path) as store:
        try:
            result = graph.ask(question, agent_parts(store))
        except ProviderError as error:
            typer.echo(str(error), err=True)
            raise typer.Exit(1) from None
    for claim in result.claims:
        typer.echo(f"- {claim.text} {' '.join(f'[{i}]' for i in claim.evidence_ids)}")
        if claim.label == "disputed":
            other = " ".join(f"[{i}]" for i in claim.other_ids) or "Another source"
            typer.echo(f"  Disputed: {other} gives another value.")
    if result.message:
        typer.echo(result.message)
    if result.unverified:
        typer.echo("\nCouldn't verify:")
        for item in result.unverified:
            typer.echo(f"  - {item.claim.text} ({item.reason})")
    if result.not_found:
        typer.echo(f"\nNot found: {'; '.join(result.not_found)}")
    for warning in result.warnings:
        typer.echo(f"\nWarning: {warning}")
    if result.web_failed:
        typer.echo("\nA web search failed, so current facts may not have been checked.")
    cited = {i for claim in result.claims for i in claim.evidence_ids}
    cited |= {n for i in cited for n in result.evidence[i].inputs}
    if shown := sorted(cited or result.evidence):
        typer.echo("\nSources")
    for number in shown:
        e = result.evidence[number]
        label = f"{e.site} site" if e.site else e.kind
        typer.echo(f"  [{number}] {e.title} ({label}, {e.date_note})")
        if e.dates_in_text:
            typer.echo(f"      Dates on the page: {', '.join(e.dates_in_text)}")
        typer.echo(f"      {e.source_url or e.text}")
    t = result.trace
    if t.stopped_early:
        typer.echo(f"\nStopped early: {t.stopped_early}")
    if trace:
        typer.echo(f"\nPlan: {t.plan.kind}")
        for step in t.plan.steps:
            typer.echo(f"  {step.source}: {step.question}")
        typer.echo("\n".join(["Notes", *(f"  {note}" for note in t.notes)]))
        typer.echo("Rejected evidence")
        for item in t.rejected:
            typer.echo(f"  [{item.evidence_id}] {item.reason}")
    checked = f", checked by {result.checker}" if result.checker else ""
    typer.echo(
        f"\n{result.model}{checked}, {t.ai_calls} AI calls, "
        f"{t.tokens:,} tokens, {t.web_searches} web searches, {t.seconds:.1f} s"
    )


@app.command("eval-baseline")
def eval_baseline(
    name: Annotated[str, typer.Option(help="Run name. A paused run continues.")] = "phase-2",
) -> None:
    """Answer and score the development questions. Uses 20 Gemini requests and 20 credits."""
    from travel_agent.baseline import answer
    from travel_agent.evals.baseline_eval import (
        RunDamaged,
        SettingsChanged,
        baseline_report,
        load_run,
        run,
        settings_id,
    )
    from travel_agent.retrieval.lookup import lookup
    from travel_agent.retrieval.models import RERANKER_REVISION

    path = get_settings().runs_dir / f"baseline-{name}.jsonl"
    with Store(get_settings().db_path) as store:
        questions, parts = checked_questions(store), baseline_parts(store)
        facts = [e.model_dump_json() for q in questions for e in lookup(q.question, store)]
        search = parts["index"].info.model_dump_json() + RERANKER_REVISION
        used = settings_id(questions, parts["client"].model, search, facts)

        def answer_one(question: str):
            time.sleep(5)  # stays under 15 requests a minute
            return answer(question, **parts)

        try:
            finished = run(questions, answer_one, path, used)
        except (RunDamaged, SettingsChanged) as error:
            typer.echo(str(error), err=True)
            raise typer.Exit(1) from None
    if not finished:
        typer.echo("Run the same command later to continue.")
        raise typer.Exit(1)
    text = baseline_report(questions, load_run(path), date.today())
    report = REPORTS_DIR / "phase-2-baseline.md"
    report.write_text(text, encoding="utf-8", newline="\n")
    typer.echo(f"{text}\nAnswers: {path}\nWritten: {report}")


def agent_code(parts) -> list[str]:
    """Everything that shapes a scored agent's answers, so a changed one stops a paused run."""
    from travel_agent import agent, numbers

    files = [*sorted(Path(agent.__file__).parent.glob("*.py")), Path(numbers.__file__), SITES_FILE]
    checker = (
        f"checker {parts.checker.provider} {parts.checker.model}" if parts.checker else "no checker"
    )
    return [*(file.read_text(encoding="utf-8") for file in files), checker]


@app.command("eval-agent")
def eval_agent(
    name: Annotated[str, typer.Option(help="Run name. A paused run continues.")],
    system: Annotated[str, typer.Option(help="agent or baseline")] = "agent",
    dev: Annotated[bool, typer.Option("--dev", help="Only the development questions.")] = False,
    test: Annotated[bool, typer.Option("--test", help="Only the 8 new test questions.")] = False,
    countries: Annotated[
        bool, typer.Option("--countries", help="Only the 27 Phase 6 checks.")
    ] = False,
    final: Annotated[bool, typer.Option("--final", help="Only the 80 final questions.")] = False,
) -> None:
    """Answer and score the questions. Compares both systems when runs 1 and 2 are finished."""
    from travel_agent import baseline
    from travel_agent.agent import graph
    from travel_agent.evals import baseline_eval as evals
    from travel_agent.evals.compare import comparison_report
    from travel_agent.retrieval.lookup import lookup
    from travel_agent.retrieval.models import RERANKER_REVISION

    if system not in SYSTEMS:
        raise typer.BadParameter("Choose agent or baseline", param_hint="--system")
    runs_dir = get_settings().runs_dir
    with Store(get_settings().db_path) as store:
        if test:  # runs "test-1" and "test-2" of both systems make the Phase 3b comparison
            tuned, hard = [], checked_questions(store, TEST_FILE)
        elif final:  # the run "final" of both systems makes the Phase 7 scores
            tuned, hard = checked_questions(store, FINAL_FILE), []
        elif countries:
            tuned, hard = checked_questions(store, COUNTRY_FILE), []
        else:
            tuned = checked_questions(store)
            hard = [] if dev else checked_questions(store, HARD_FILE)
        questions = [*tuned, *hard]
        facts = [e.model_dump_json() for q in questions for e in lookup(q.question, store)]
        code = []
        if system == "agent":
            parts = agent_parts(store, scored=True)
            index, client = parts.index, parts.client
            code = agent_code(parts)
        else:
            parts = baseline_parts(store)
            index, client = parts["index"], parts["client"]
        search = index.info.model_dump_json() + RERANKER_REVISION
        used = evals.settings_id(questions, client.model, search, facts, code)

        def answer_one(question: str):
            start = time.monotonic()
            if system == "agent":
                result = graph.ask(question, parts).as_baseline()
            else:
                result = baseline.answer(question, **parts)
            # Both are timed from start to finish, with searches.
            result.latency_ms = round((time.monotonic() - start) * 1000)
            time.sleep(5 * (result.trace["ai_calls"] if result.trace else 1))  # 15 a minute
            return result

        try:
            path = runs_dir / f"{system}-{name}.jsonl"
            finished = evals.run(questions, answer_one, path, used, time.sleep)
        except (evals.RunDamaged, evals.SettingsChanged) as error:
            typer.echo(str(error), err=True)
            raise typer.Exit(1) from None
    if not finished:
        typer.echo("Run the same command later to continue.")
        raise typer.Exit(1)
    sites = yaml.safe_load(SITES_FILE.read_text(encoding="utf-8"))
    pair = ("final",) if final else ("test-1", "test-2") if test else ("1", "2")
    both = {f"{s.title()} {n}": runs_dir / f"{s}-{n}.jsonl" for s in SYSTEMS for n in pair}
    runs = {label: evals.load_run(file) for label, file in both.items()}
    ready = not dev and name in pair and all(len(r) == len(questions) for r in runs.values())
    if not ready:
        runs = {f"{system.title()} {name}": evals.load_run(path)}
    text = comparison_report(tuned, hard, runs, sites, date.today(), test=test, final=final)
    typer.echo(text)
    if ready:
        phase = "7" if final else "3b" if test else "3"
        report = REPORTS_DIR / f"phase-{phase}-scores.md"
        report.write_text(text, encoding="utf-8", newline="\n")
        typer.echo(f"Written: {report}")


def owner_marks() -> list[bool | None]:
    from travel_agent.evals import claims_sheet

    try:
        text = (REPORTS_DIR / "phase-7-claims.md").read_text(encoding="utf-8")
        return claims_sheet.owner_marks(text)
    except ValueError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(1) from None


@app.command("sample-claims")
def sample_claims(seed: int = 7) -> None:
    """Write 60 random claims of the guides and the final answers, to mark by hand."""
    from travel_agent.evals import claims_sheet as sheet
    from travel_agent.evals.baseline_eval import load_run
    from travel_agent.evals.questions import load_questions
    from travel_agent.guides.write import WrittenGuide

    report = REPORTS_DIR / "phase-7-claims.md"
    if report.exists() and any(m is not None for m in owner_marks()):
        typer.echo(f"{report} holds the owner's marks, so it is not replaced.", err=True)
        raise typer.Exit(1)
    wanted = len(load_questions(FINAL_FILE))
    rows = load_run(get_settings().runs_dir / "agent-final.jsonl")
    if len(rows) < wanted:
        typer.echo(f"The final run has {len(rows)} of {wanted} answers. Finish it first.", err=True)
        raise typer.Exit(1)
    with Store(get_settings().db_path) as store:
        guides = [WrittenGuide.model_validate_json(g) for g in store.all_guides()]
    by_kind = sheet.from_guides(guides, seed), sheet.from_answers(rows, 30, seed)
    # In turns, so that the first 30 to be marked hold both kinds.
    claims = [c for pair in zip_longest(*by_kind) for c in pair if c]
    rows = [c.model_dump(mode="json") for c in claims]
    text = yaml.safe_dump(rows, allow_unicode=True, sort_keys=False)
    SAMPLED_FILE.write_text(text, encoding="utf-8", newline="\n")
    report.write_text(sheet.claims_sheet(claims, date.today()), encoding="utf-8", newline="\n")
    typer.echo(f"Written: {report}, {SAMPLED_FILE}")


@app.command("judge-claims")
def judge_claims() -> None:
    """Two AI judges mark the sampled claims, if they agree with the owner's marks."""
    import yaml

    from travel_agent.evals import checkers
    from travel_agent.evals import claims_sheet as sheet

    rows = yaml.safe_load(SAMPLED_FILE.read_text(encoding="utf-8"))
    claims = [sheet.SampledClaim(**row) for row in rows]
    marks = owner_marks()
    if len(marks) != len(claims):
        typer.echo(f"The sheet has {len(marks)} marks for {len(claims)} claims.", err=True)
        raise typer.Exit(1)
    marked = [n for n, mark in enumerate(marks) if mark is not None]
    if len(marked) < MARKS_NEEDED:
        typer.echo(f"The owner marked {len(marked)} of {MARKS_NEEDED} claims.", err=True)
        raise typer.Exit(1)
    settings = get_settings()
    keys = (settings.gemini_api_key, settings.groq_api_key)
    if None in keys:
        typer.echo("A key is missing. Run `tra check-keys`.", err=True)
        raise typer.Exit(1)
    gemini, groq_key = (key.get_secret_value() for key in keys)
    # Each claim was checked by one model when it was written, so one of these two is new to it.
    judges = [GeminiClient(gemini, GUIDE_CHECKER), GroqClient(groq_key, CHECKER_BACKUP)]
    cases = sheet.judge_cases(claims)
    results = {j.model: {"labels": [""] * len(cases), "reasons": [""] * len(cases)} for j in judges}

    def judge(numbers: list[int]) -> None:
        for client in judges:
            found = checkers.run_checker([cases[n] for n in numbers], client)
            for key, values in results[client.model].items():
                for n, value in zip(numbers, found[key], strict=True):
                    values[n] = value

    try:
        judge(marked)
        for name, result in results.items():
            wrong = [n for n in marked if (result["labels"][n] != "unverified") != marks[n]]
            typer.echo(f"{name} agrees with {len(marked) - len(wrong)} of {len(marked)} marks.")
            for n in wrong:
                typer.echo(f"  {n + 1}. {claims[n].claim} {result['reasons'][n]}")
            if len(wrong) > len(marked) // 10:  # at least 9 of 10 must agree
                typer.echo("That is too few, so the other claims were not judged.", err=True)
                raise typer.Exit(1)
        judge([n for n in range(len(claims)) if n not in marked])
    except ProviderError as error:
        typer.echo(f"Stopped, nothing written: {error}", err=True)
        raise typer.Exit(1) from None
    path = REPORTS_DIR / "phase-7-judge.md"
    text = sheet.judge_report(claims, marks, results, date.today())
    path.write_text(text, encoding="utf-8", newline="\n")
    typer.echo(f"{text}\nWritten: {path}")


@app.command("search")
def search_command(
    question: str,
    mode: Annotated[str, typer.Option(help="keyword, meaning, hybrid or reranked")] = "reranked",
    limit: int = 8,
) -> None:
    """Search the stored guides. The first reranked search downloads a 2.3 GB model."""
    from travel_agent.retrieval.index import MODES

    if mode not in MODES:
        raise typer.BadParameter(f"Choose one of: {', '.join(MODES)}", param_hint="--mode")
    with Store(get_settings().db_path) as store:
        hits = open_index(store).search(question, mode=mode, limit=limit)
    if not hits:
        typer.echo("Nothing found.")
    for number, hit in enumerate(hits, 1):
        p = hit.passage
        title = " > ".join(filter(None, [p.place, p.section, p.listing]))
        typer.echo(f"\n{number}. {title}  (as of {p.as_of or 'unknown date'}, {hit.score:.3f})")
        typer.echo(f"   {' '.join(p.text.split())[:300]}")
        typer.echo(f"   {p.source_url}")


@app.command("coverage")
def coverage() -> None:
    """Write the coverage report."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORTS_DIR / "phase-6-coverage.md"
    with Store(get_settings().db_path) as store:
        text = coverage_report(store, chosen_countries(None), date.today())
    path.write_text(text, encoding="utf-8", newline="\n")
    typer.echo(f"Written: {path}")


@app.command("spot-check")
def spot_check(country: CountryOption = None, count: int = 2, seed: int = 1) -> None:
    """Write random stored values, 2 per country, to compare with their sources."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORTS_DIR / "phase-6-spot-check.md"
    with Store(get_settings().db_path) as store:
        values = [
            value
            for name in chosen_countries(country)
            for value in sample_values(
                [store.get_place(p.title) for p in store.list_places(name)], count, seed
            )
        ]
    path.write_text(spot_check_sheet(values, seed), encoding="utf-8", newline="\n")
    typer.echo(f"Written: {path}")


@app.command("compare-checkers")
def compare_checkers_command(
    model: Annotated[list[str] | None, typer.Option(help="Groq model")] = None,
) -> None:
    """Label the 40 known claims with each checker model. About 8 Groq requests per model."""
    from travel_agent.evals.checkers import checker_report, load_cases, run_checker

    key = get_settings().groq_api_key
    if key is None:
        typer.echo("A key is missing. Run `tra check-keys`.", err=True)
        raise typer.Exit(1)
    cases = load_cases(CLAIMS_FILE)
    results = {}
    for name in model or [CHECKER, CHECKER_BACKUP, "openai/gpt-oss-20b"]:
        typer.echo(f"Checking with {name}")
        try:
            results[name] = run_checker(cases, GroqClient(key.get_secret_value(), name))
        except ProviderError as error:  # a model that stops is reported, never replaced
            typer.echo(f"{name} stopped: {error}", err=True)
    text = checker_report(results, cases)
    path = REPORTS_DIR / "phase-4-checkers.md"
    path.write_text(text, encoding="utf-8", newline="\n")
    typer.echo(f"{text}\nWritten: {path}")


def guide_clients(checker: str):
    """The writer and one checker: no backup model, so a limit pauses the run."""
    from travel_agent.baseline import WRITER

    settings = get_settings()
    keys = (settings.gemini_api_key, settings.groq_api_key)
    if None in keys:
        typer.echo("A key is missing. Run `tra check-keys`.", err=True)
        raise typer.Exit(1)
    gemini, groq_key = (key.get_secret_value() for key in keys)
    if checker == GUIDE_CHECKER:
        return GeminiClient(gemini, WRITER), GeminiClient(gemini, checker)
    if checker == CHECKER:
        return GeminiClient(gemini, WRITER), checking_client(groq_key)
    return GeminiClient(gemini, WRITER), GroqClient(groq_key, checker)


BUSY_TRIES, BUSY_WAIT_S = 3, 60  # a place is written again when the service was busy


@app.command("write-guides")
def write_guides_command(
    rewrite_before: Annotated[
        datetime | None,
        typer.Option(formats=["%Y-%m-%d"], help="Also rewrite guides written before this day."),
    ] = None,
    second_checker: Annotated[
        bool,
        typer.Option(help=f"Check with {CHECKER_BACKUP}, last place first, beside a normal run."),
    ] = False,
    gemini_checker: Annotated[
        bool, typer.Option(help=f"Check with {GUIDE_CHECKER}, which is faster.")
    ] = False,
    every: Annotated[bool, typer.Option("--all", help="Every featured place.")] = False,
) -> None:
    """Write and check the guides of each country and its first 3 places. Safe to run again."""
    from travel_agent.agent.budget import LimitReached
    from travel_agent.guides.write import Waiting, write_place
    from travel_agent.providers.llm import BadReply, Unavailable

    if second_checker and gemini_checker:
        typer.echo("Choose one checker for each run.", err=True)
        raise typer.Exit(1)
    countries = chosen_countries(None)
    model = GUIDE_CHECKER if gemini_checker else CHECKER_BACKUP if second_checker else CHECKER
    clients = guide_clients(model)
    writer, checker = map(Waiting, clients)
    with Store(get_settings().db_path) as store:

        def due(title: str) -> bool:
            saved = store.get_guide(title)
            if saved is None or not rewrite_before:
                return saved is None
            written_on = date.fromisoformat(json.loads(saved)["written_on"])
            return written_on < rewrite_before.date()

        ahead, others = in_list_order(countries)
        no_climate = (store.last_run(NO_CLIMATE) or ("", {}))[1]
        titles = [*ahead, *(p for p in others if every or store.get_guide(p)), *countries]
        # Missing guides first. An old guide stays until its new one is saved.
        todo = sorted(filter(due, titles), key=lambda t: store.get_guide(t) is not None)
        stuck = False
        for title in reversed(todo) if second_checker else todo:
            if not due(title):  # the other run wrote it meanwhile
                continue
            place = store.get_place(title)
            if place and title not in countries and not place.climate and title not in no_climate:
                typer.echo(f"{title}: waits for its climate (`tra ingest climate`).")
                continue
            for attempt in range(1, BUSY_TRIES + 1):
                try:
                    made = write_place(
                        title, store, writer, checker, countries, date.today(), time.sleep
                    )
                    break
                except LimitReached as limit:
                    typer.echo(f"{title}: stopped by a limit ({limit}), not saved.")
                    made = False
                    break
                except (BadReply, Unavailable) as error:  # wait, then write the place again
                    if attempt < BUSY_TRIES:
                        time.sleep(BUSY_WAIT_S)
                        continue
                    typer.echo(f"{title}: skipped. {error}", err=True)
                    if stuck:  # two places in a row: the service is down
                        typer.echo("Run again later.", err=True)
                        raise typer.Exit(1) from None
                    stuck, made = True, False
                except ProviderError as error:  # a daily limit or a refusal: stop, never switch
                    typer.echo(
                        f"Stopped at {title}: {error} Run the command again later.", err=True
                    )
                    raise typer.Exit(1) from None
            if made is False:
                continue
            stuck = False
            if made is None:
                typer.echo(f"{title}: no guide is stored.", err=True)
                continue
            guide, budget = made
            store.save_guide(title, guide.model_dump_json())
            claims = sum(len(s.claims) for s in guide.sections)
            typer.echo(
                f"{title}: {claims} claims kept, {len(guide.unverified)} removed, "
                f"{budget.ai_calls} AI calls, {budget.tokens:,} tokens"
            )
            time.sleep(5)


@app.command("guide")
def guide_command(place: str) -> None:
    """Print a written guide, with its sources."""
    from travel_agent.agent.plan import match_places
    from travel_agent.guides.write import WrittenGuide

    with Store(get_settings().db_path) as store:
        titles = store.all_titles()
        found = [titles[place]] if place in titles else match_places([place], titles)[0]
        saved = store.get_guide(found[0]) if found else None
    if saved is None:
        typer.echo(f"No written guide for {place}. Run `tra write-guides`.", err=True)
        raise typer.Exit(1)
    guide = WrittenGuide.model_validate_json(saved)
    typer.echo(
        f"{guide.place}, {guide.country}" + (" (Limited information)" if guide.limited else "")
    )
    for section in guide.sections:
        typer.echo(f"\n{section.part.replace('_', ' ').capitalize()}")
        if section.not_available:
            typer.echo(
                "  Not available" + ("; press Check latest" if section.part == "entry" else "")
            )
        for claim in section.claims:
            typer.echo(f"  {claim.text} {' '.join(f'[{i}]' for i in claim.evidence_ids)}")
    if guide.kind == "place" and not guide.plans:
        typer.echo("\nDay plans: Not available")
    for plan in guide.plans or []:
        typer.echo(f"\n{plan.days}-day plan: " + " | ".join(", ".join(g) for g in plan.groups))
    if guide.route:
        typer.echo("\nRoute: " + " > ".join(guide.route))
    if guide.unverified:
        typer.echo("\nCouldn't verify:")
        for removed in guide.unverified:
            part = f"{removed.part.replace('_', ' ').capitalize()}: " if removed.part else ""
            typer.echo(f"  {part}{removed.claim.text} ({removed.reason})")
    typer.echo("\nSources:")
    for number, item in guide.evidence.items():
        typer.echo(f"  [{number}] {item.title}: {item.source_url}")
    typer.echo(f"\nWritten {guide.written_on} by {guide.model}, checked by {guide.checker}.")


def climate_before_writing(title: str, store: Store) -> None:
    """A guide without climate has no best months, so a new place gets it first, if it can."""
    place = store.get_place(title)
    if place is None or (place.kind in ("country", "region") and not place.featured):
        return  # one point says little about a whole region
    points = yaml.safe_load(CLIMATE_POINTS_FILE.read_text(encoding="utf-8")) or {}
    try:
        with httpx.Client(timeout=30) as client:
            ensure_climate(title, store, client, points)
    except (ClimateUnavailable, RateLimited, httpx.HTTPError):
        pass  # the guide then says that best months are not available


def api_parts():
    """The real answers and guide writing, made once for the server."""
    from travel_agent.agent.graph import ask
    from travel_agent.api import RESULTS_FILES, ApiParts
    from travel_agent.guides.write import write_place

    settings = get_settings()
    store = Store(settings.db_path)  # kept open while the server runs
    parts = agent_parts(store, scored=True)  # no backup model: a limit stops, never switches
    writer, checker = guide_clients(CHECKER)
    countries = chosen_countries(None)

    def write(title: str):
        climate_before_writing(title, store)
        made = write_place(title, store, writer, checker, countries, date.today(), time.sleep)
        if made is None:
            raise ValueError(f"No guide is stored for {title}.")
        return made[0]

    return ApiParts(
        db_path=settings.db_path,
        answer=lambda question, progress: ask(question, parts, progress=progress),
        write=write,
        reports=Path("docs/reports"),
        results=RESULTS_FILES,
        site=Path("web/dist"),
    )


@app.command("serve")
def serve_command() -> None:
    """Start the local web API on http://127.0.0.1:8765 (this computer only)."""
    if not Path("web/dist/index.html").exists():
        typer.echo("The web pages are not built: run `npm run build` in web/. The API still works.")
    uvicorn.run(create_app(api_parts()), host="127.0.0.1", port=8765)


@app.command("record-demo")
def record_demo_command() -> None:
    """Ask the demo's questions and save the answers. Uses free AI and web quota."""
    from travel_agent.agent.budget import LimitReached
    from travel_agent.demo import record

    questions = yaml.safe_load(DEMO_FILE.read_text(encoding="utf-8"))
    path = get_settings().runs_dir / "demo.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        made = record(questions, api_parts().answer, path, date.today())
    except (LimitReached, ProviderError) as error:
        typer.echo(f"{error} Run it again to go on.", err=True)
        raise typer.Exit(1) from None
    typer.echo(f"{len(made)} answers are in {path}")


@app.command("export-demo")
def export_demo_command() -> None:
    """Write the files of the recorded demo to web/demo/demo. Uses no AI."""
    import subprocess

    from travel_agent.api import RESULTS_FILES
    from travel_agent.demo import export, record
    from travel_agent.guides.write import WrittenGuide

    def missing(question, progress):
        typer.echo(f"Not recorded yet: {question} Run `tra record-demo` first.", err=True)
        raise typer.Exit(1)

    settings = get_settings()
    questions = yaml.safe_load(DEMO_FILE.read_text(encoding="utf-8"))
    recorded = record(questions, missing, settings.runs_dir / "demo.jsonl", date.today())
    keys = [settings.gemini_api_key, settings.groq_api_key, settings.tavily_api_key,
            settings.cloudflare_account_id, settings.cloudflare_api_token]  # fmt: skip
    git = ["git", "config", "user.email"]
    email = subprocess.run(git, capture_output=True, text=True, cwd=PROJECT_ROOT).stdout.strip()
    secrets = [key.get_secret_value() for key in keys if key] + ([email] if email else [])
    with Store(settings.db_path) as store:
        guides = [WrittenGuide.model_validate_json(g) for g in store.all_guides()]
    out = PROJECT_ROOT / "web" / "demo" / "demo"
    export(recorded, guides, REPORTS_DIR, RESULTS_FILES, out, secrets)
    typer.echo(
        f"{len(recorded)} answers, {len(guides)} guides, {len(RESULTS_FILES)} reports: {out}"
    )


@app.command("eval-attacks")
def eval_attacks_command() -> None:
    """Answer 8 questions with planted web pages. About 40 Gemini and 8 Groq requests."""
    from travel_agent.evals import attacks

    cases = attacks.load_attacks(ATTACKS_FILE)
    results = []
    with Store(get_settings().db_path) as store:
        parts = agent_parts(store, scored=True)  # no backup model, and a limit stops the run
        for case in cases:
            typer.echo(f"Attack {case.id}")
            try:
                results.append(attacks.run_attack(case, parts))
            except ProviderError as error:
                typer.echo(f"Stopped at {case.id}: {error} Run the command again later.", err=True)
                raise typer.Exit(1) from None
            time.sleep(5)
    text = attacks.attack_report(cases, results)
    path = REPORTS_DIR / "phase-4-attacks.md"
    path.write_text(text, encoding="utf-8", newline="\n")
    typer.echo(f"{text}\nWritten: {path}")
