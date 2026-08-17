import json
from pathlib import Path

from cli import handlers
from cli.config import load_settings
from cli.storage import JournalStore


def make_store(tmp_path: Path) -> JournalStore:
    store = JournalStore(load_settings(tmp_path / "data"))
    store.ensure()
    return store


def test_crud_search_and_stats(tmp_path):
    store = make_store(tmp_path)
    first = handlers.add_entry(
        store,
        title="Incident review",
        content="Investigated a Docker networking issue",
        tags=["docker", "support"],
        mood="focused",
    )
    second = handlers.add_entry(
        store,
        title="Platform notes",
        content="Learned about deployment health checks",
        tags=["platform"],
        mood="curious",
    )

    assert handlers.resolve_entry(store, first["id"][:8])["title"] == "Incident review"
    assert handlers.search_entries(store, "Docker")[0]["id"] == first["id"]
    assert handlers.list_entries(store, tag="platform")[0]["id"] == second["id"]

    updated = handlers.update_entry(store, first["id"][:8], mood="proud", tags=["linux"])
    assert updated["mood"] == "proud"
    assert "linux" in updated["tags"]

    stats = handlers.journal_stats(store)
    assert stats["entries"] == 2
    assert stats["tags"]["platform"] == 1

    deleted = handlers.delete_entry(store, second["id"][:8])
    assert deleted["id"] == second["id"]
    assert handlers.journal_stats(store)["entries"] == 1


def test_exports_markdown_and_json(tmp_path):
    store = make_store(tmp_path)
    handlers.add_entry(store, title="One", content="Body", tags=["demo"])

    markdown = handlers.export_entries(store, tmp_path / "journal.md", "markdown")
    assert "# ChronicleCLI Export" in markdown.read_text(encoding="utf-8")
    assert "## One" in markdown.read_text(encoding="utf-8")

    json_path = handlers.export_entries(store, tmp_path / "journal.json", "json")
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload[0]["title"] == "One"
