from travel_agent.config import Settings


def test_paths_come_from_data_dir(tmp_path):
    s = Settings(data_dir=tmp_path, _env_file=None)
    assert s.raw_dir == tmp_path / "raw"
    assert s.db_path == tmp_path / "travel.sqlite"
    assert s.cache_dir == tmp_path / "cache"


def test_keys_are_hidden_when_printed(tmp_path):
    s = Settings(data_dir=tmp_path, gemini_api_key="secret-value", _env_file=None)
    assert s.gemini_api_key.get_secret_value() == "secret-value"
    assert "secret-value" not in repr(s)


def test_blank_key_counts_as_missing(tmp_path):
    assert Settings(data_dir=tmp_path, groq_api_key="", _env_file=None).groq_api_key is None
