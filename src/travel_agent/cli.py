"""The `tra` command."""

import sys
import time
from typing import Annotated

import httpx
import typer

from travel_agent.config import get_settings
from travel_agent.ingest.download import DownloadError, download
from travel_agent.providers.check import check_keys, load_cases, run_case
from travel_agent.providers.llm import GeminiClient, GroqClient, ProviderError

app = typer.Typer(help="Travel research agent", no_args_is_help=True)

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
