import pytest
from conftest import make_guide
from typer.testing import CliRunner

from travel_agent import cli as cli_module
from travel_agent.config import Settings
from travel_agent.store import Store


@pytest.fixture
def cli(tmp_path, monkeypatch):
    settings = Settings(data_dir=tmp_path, _env_file=None)
    monkeypatch.setattr(cli_module, "get_settings", lambda: settings)
    with Store(settings.db_path) as store:
        store.replace_guides("Japan", [make_guide()])
    return lambda *args: CliRunner().invoke(cli_module.app, list(args))


def test_show_unknown_place_suggests_matches(cli):
    result = cli("show", "Kyotto")
    assert result.exit_code == 1 and "Kyoto" in result.output


def test_show_prints_gaps_and_sources(cli):
    out = cli("show", "kyoto").output
    assert "oldid=" in out
    assert "Climate: Not available" in out
    assert "Missing sections" in out and "Eat" in out


def test_show_flags_undated_prices(cli):
    assert "¥500 (listing last edited 2024-05-01)" in cli("show", "Kyoto").output


def test_unknown_country_is_refused(cli):
    result = cli("ingest", "climate", "--country", "Atlantis")
    assert result.exit_code == 1 and "Atlantis" in result.output
