"""The `tra` command."""

import sys

import typer

app = typer.Typer(help="Travel research agent", no_args_is_help=True)

# Windows terminals may default to an encoding that cannot print place names.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8")


@app.callback()
def main() -> None:
    """Build and inspect the travel database."""
