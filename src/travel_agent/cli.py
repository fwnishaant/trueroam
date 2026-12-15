"""The `tra` command."""

import sys

import httpx
import typer

from travel_agent.config import get_settings
from travel_agent.ingest.download import DownloadError, download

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
