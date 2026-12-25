import re

import yaml

from travel_agent.config import PROJECT_ROOT, Settings
from travel_agent.models import CountryFact


def test_paths_come_from_data_dir(tmp_path):
    s = Settings(data_dir=tmp_path, _env_file=None)
    assert s.raw_dir == tmp_path / "raw"
    assert s.db_path == tmp_path / "travel.sqlite"


def test_keys_are_hidden_when_printed(tmp_path):
    s = Settings(data_dir=tmp_path, gemini_api_key="secret-value", _env_file=None)
    assert s.gemini_api_key.get_secret_value() == "secret-value"
    assert "secret-value" not in repr(s)


def test_blank_key_counts_as_missing(tmp_path):
    assert Settings(data_dir=tmp_path, groq_api_key="", _env_file=None).groq_api_key is None
    blank = Settings(data_dir=tmp_path, cloudflare_api_token=" ", _env_file=None)
    assert blank.cloudflare_api_token is None


def test_every_country_has_checked_sites_and_numbers():
    config = PROJECT_ROOT / "config"
    text = (config / "official_sites.yaml").read_text(encoding="utf-8")
    sites = yaml.safe_load(text)
    overrides = yaml.safe_load((config / "fact_overrides.yaml").read_text(encoding="utf-8"))
    countries = yaml.safe_load((config / "countries.yaml").read_text(encoding="utf-8"))
    # Basic countries may have checked facts too, such as their time zones.
    assert set(sites) == set(countries) <= set(overrides) and len(countries) == 30
    for country in countries:
        assert sites[country]["entry"] and sites[country]["advice"], country
        numbers = [CountryFact(**f) for f in overrides[country] if f["name"] == "emergency_number"]
        assert numbers and all(n.note and n.source_url for n in numbers), country
    for line in text.splitlines():
        host, _, comment = line.strip().removeprefix("- ").partition("  # ")
        if line.strip().startswith("- "):
            assert comment, f"{host}: who runs it?"
            # "gov.uk" alone covers every British government site, so it must be on purpose.
            bare = re.fullmatch(r"(gov|go|gob|gouv|govt)\.[a-z]{2}", host)
            assert not bare or "Meant" in comment, host


def test_every_official_site_is_written_as_addresses_are_compared():
    from travel_agent.agent.sources import _host
    from travel_agent.cli import SITES_FILE

    sites = yaml.safe_load(SITES_FILE.read_text(encoding="utf-8"))
    entries = [s for topics in sites.values() for found in topics.values() for s in found]
    assert [s for s in entries if s != _host(s)] == []
