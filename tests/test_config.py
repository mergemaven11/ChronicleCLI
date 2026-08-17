from cli.config import ENV_DATA_DIR, load_settings


def test_env_override(monkeypatch, tmp_path):
    target = tmp_path / "chronicle-data"
    monkeypatch.setenv(ENV_DATA_DIR, str(target))
    settings = load_settings()
    assert settings.data_dir == target.resolve()
    assert settings.entries_file == target.resolve() / "entries.json"
