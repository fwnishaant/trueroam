"""The `tra` command."""

import sys
import time
from typing import Annotated

import httpx
import typer
import yaml

from travel_agent.config import PROJECT_ROOT, get_settings
from travel_agent.ingest.climate import ingest_climate
from travel_agent.ingest.download import DownloadError, download
from travel_agent.ingest.dump import iter_pages, read_wikidata_ids
from travel_agent.ingest.facts import PROPERTIES, apply_overrides, fetch_facts
from travel_agent.ingest.pipeline import ConfigError, build_guides, load_countries
from travel_agent.providers.check import check_keys, load_cases, run_case
from travel_agent.providers.llm import GeminiClient, GroqClient, ProviderError
from travel_agent.store import Store

app = typer.Typer(help="Travel research agent", no_args_is_help=True)
ingest = typer.Typer(help="Load source data into the database", no_args_is_help=True)
app.add_typer(ingest, name="ingest")
COUNTRIES_FILE = PROJECT_ROOT / "config" / "countries.yaml"
OVERRIDES_FILE = PROJECT_ROOT / "config" / "fact_overrides.yaml"
CountryOption = Annotated[list[str] | None, typer.Option("--country", help="Default: all")]


def chosen_countries(names: list[str] | None) -> dict[str, list[str]]:
    configured = load_countries(COUNTRIES_FILE)
    unknown = set(names or []) - set(configured)
    if unknown:
        typer.echo(f"Not in config/countries.yaml: {', '.join(sorted(unknown))}", err=True)
        raise typer.Exit(1)
    return {c: p for c, p in configured.items() if not names or c in names}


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
def download_dump() -> None:
    """Download the Wikivoyage dump (about 135 MB). Safe to stop and run again."""
    raw = get_settings().raw_dir
    with httpx.Client(timeout=120) as client:
        for name in (PAGE_PROPS, ARTICLES):
            typer.echo(f"Downloading {name} ...")
            try:
                path = download(DUMP_URL + name, raw / name, client)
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
            countries, iter_pages(raw / ARTICLES), read_wikidata_ids(raw / PAGE_PROPS)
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
        for name in chosen_countries(country):
            place = store.get_place(name)
            if place is None or place.wikidata_id is None:
                typer.echo(f"{name} is not loaded. Run `tra ingest guides` first.", err=True)
                raise typer.Exit(1)
            try:
                facts = fetch_facts(place.wikidata_id, client)
            except httpx.HTTPError as error:
                typer.echo(f"Wikidata did not respond ({type(error).__name__}).", err=True)
                raise typer.Exit(1) from None
            facts = apply_overrides(facts, overrides.get(name, []))
            store.replace_facts(name, facts)
            typer.echo(f"\n{name}")
            for fact in facts:
                typer.echo(
                    f"  {fact.name}: {fact.value}" + (f" ({fact.note})" if fact.note else "")
                )
            missing = set(PROPERTIES) - {fact.name for fact in facts}
            if missing:
                typer.echo(f"  Not available: {', '.join(sorted(missing))}")


@ingest.command("climate")
def ingest_climate_command(country: CountryOption = None) -> None:
    """Save monthly climate for featured places: about 4 minutes each, to respect free limits."""
    with Store(get_settings().db_path) as store, httpx.Client(timeout=120) as client:
        featured = [
            p.title
            for name in chosen_countries(country)
            for p in store.list_places(name)
            if p.featured
        ]
        if not featured:
            typer.echo("No places are loaded. Run `tra ingest guides` first.", err=True)
            raise typer.Exit(1)
        run = ingest_climate(featured, store, client)
    for place, reason in run.unavailable.items():
        typer.echo(f"Not available: {place} ({reason})")
    done = len(featured) - len(run.remaining) - len(run.unavailable)
    typer.echo(f"{done} of {len(featured)} featured places have climate data.")
    if run.remaining:
        typer.echo("Stopped early. Run the same command later to continue.")
        raise typer.Exit(1)
