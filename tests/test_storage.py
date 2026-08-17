import json
from pathlib import Path

from cli.config import load_settings
from cli.storage import JournalStore, SCHEMA_VERSION


def make_store(tmp_path: Path) -> JournalStore:
    return JournalStore(load_settings(tmp_path / "data"))


def test_ensure_creates_versioned_store(tmp_path):
    store = make_store(tmp_path)
    path = store.ensure()
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload == {"schema_version": SCHEMA_VERSION, "entries": []}


def test_legacy_list_is_migrated(tmp_path):
    store = make_store(tmp_path)
    store.settings.data_dir.mkdir(parents=True)
    store.path.write_text(
        json.dumps([
            {
                "Title": "Legacy title",
                "Entry": "Legacy body",
                "timestamp": "05/16/2024 @ 01:02:03 PM",
            }
        ]),
        encoding="utf-8",
    )
    state = store.load_state()
    assert state["schema_version"] == SCHEMA_VERSION
    assert state["entries"][0]["title"] == "Legacy title"
    assert state["entries"][0]["content"] == "Legacy body"
    persisted = json.loads(store.path.read_text(encoding="utf-8"))
    assert persisted["schema_version"] == SCHEMA_VERSION


def test_save_creates_backup_and_atomic_state(tmp_path):
    store = make_store(tmp_path)
    store.ensure()
    state = store.load_state()
    state["entries"].append(
        {
            "id": "1",
            "title": "A",
            "content": "B",
            "created_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:00Z",
            "tags": [],
            "mood": None,
        }
    )
    store.save_state(state)
    assert json.loads(store.path.read_text(encoding="utf-8"))["entries"][0]["title"] == "A"
    assert list(store.settings.backup_dir.glob("entries-*.json"))
