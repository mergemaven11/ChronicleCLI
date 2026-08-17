"""Application logic for ChronicleCLI commands."""
from __future__ import annotations

import json
import uuid
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

from .storage import JournalStore, StorageError, utc_now


class EntryNotFound(ValueError):
    """Raised when an entry ID or prefix cannot be resolved."""


class AmbiguousEntry(ValueError):
    """Raised when an ID prefix matches more than one entry."""


def _clean_tags(tags: Iterable[str] | None) -> list[str]:
    if not tags:
        return []
    cleaned = [str(tag).strip() for tag in tags if str(tag).strip()]
    return list(dict.fromkeys(cleaned))


def add_entry(
    store: JournalStore,
    *,
    title: str,
    content: str,
    tags: Iterable[str] | None = None,
    mood: str | None = None,
) -> dict[str, Any]:
    now = utc_now()
    entry = {
        "id": str(uuid.uuid4()),
        "title": title.strip() or "Untitled",
        "content": content.strip(),
        "created_at": now,
        "updated_at": now,
        "tags": _clean_tags(tags),
        "mood": mood.strip() if mood and mood.strip() else None,
    }
    state = store.load_state()
    state["entries"].append(entry)
    store.save_state(state)
    return entry


def list_entries(
    store: JournalStore,
    *,
    limit: int | None = None,
    tag: str | None = None,
    mood: str | None = None,
) -> list[dict[str, Any]]:
    entries = store.list_entries()
    if tag:
        needle = tag.casefold()
        entries = [e for e in entries if any(t.casefold() == needle for t in e.get("tags", []))]
    if mood:
        needle = mood.casefold()
        entries = [e for e in entries if str(e.get("mood") or "").casefold() == needle]
    if limit is not None:
        entries = entries[: max(limit, 0)]
    return entries


def resolve_entry(store: JournalStore, entry_id: str) -> dict[str, Any]:
    needle = entry_id.strip()
    entries = store.load_state()["entries"]
    exact = [entry for entry in entries if entry["id"] == needle]
    if exact:
        return exact[0]
    matches = [entry for entry in entries if entry["id"].startswith(needle)]
    if not matches:
        raise EntryNotFound(f"No journal entry matches '{entry_id}'.")
    if len(matches) > 1:
        raise AmbiguousEntry(f"Entry ID prefix '{entry_id}' matches {len(matches)} entries.")
    return matches[0]


def search_entries(
    store: JournalStore,
    query: str,
    *,
    tag: str | None = None,
) -> list[dict[str, Any]]:
    needle = query.casefold().strip()
    matches: list[dict[str, Any]] = []
    for entry in store.list_entries():
        haystack = " ".join(
            [
                entry.get("title", ""),
                entry.get("content", ""),
                " ".join(entry.get("tags", [])),
                str(entry.get("mood") or ""),
                entry.get("created_at", ""),
            ]
        ).casefold()
        if needle and needle not in haystack:
            continue
        if tag and not any(t.casefold() == tag.casefold() for t in entry.get("tags", [])):
            continue
        matches.append(entry)
    return matches


def update_entry(
    store: JournalStore,
    entry_id: str,
    *,
    title: str | None = None,
    content: str | None = None,
    tags: Iterable[str] | None = None,
    mood: str | None = None,
    replace_tags: bool = False,
    clear_mood: bool = False,
) -> dict[str, Any]:
    target = resolve_entry(store, entry_id)
    state = store.load_state()
    for entry in state["entries"]:
        if entry["id"] != target["id"]:
            continue
        if title is not None:
            entry["title"] = title.strip() or "Untitled"
        if content is not None:
            entry["content"] = content.strip()
        if replace_tags:
            entry["tags"] = _clean_tags(tags)
        elif tags:
            entry["tags"] = _clean_tags([*entry.get("tags", []), *tags])
        if clear_mood:
            entry["mood"] = None
        elif mood is not None:
            entry["mood"] = mood.strip() or None
        entry["updated_at"] = utc_now()
        store.save_state(state)
        return entry
    raise EntryNotFound(f"No journal entry matches '{entry_id}'.")


def delete_entry(store: JournalStore, entry_id: str) -> dict[str, Any]:
    target = resolve_entry(store, entry_id)
    state = store.load_state()
    state["entries"] = [entry for entry in state["entries"] if entry["id"] != target["id"]]
    store.save_state(state)
    return target


def journal_stats(store: JournalStore) -> dict[str, Any]:
    entries = store.list_entries()
    tags = Counter(tag for entry in entries for tag in entry.get("tags", []))
    moods = Counter(str(entry.get("mood")) for entry in entries if entry.get("mood"))
    return {
        "entries": len(entries),
        "tags": dict(tags.most_common()),
        "moods": dict(moods.most_common()),
        "newest": entries[0]["created_at"] if entries else None,
        "oldest": entries[-1]["created_at"] if entries else None,
        "storage_file": str(store.path),
    }


def export_entries(store: JournalStore, output: Path, format_name: str = "markdown") -> Path:
    entries = store.list_entries()
    output = output.expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    format_name = format_name.lower()

    if format_name == "json":
        output.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return output
    if format_name not in {"markdown", "md"}:
        raise ValueError("Export format must be 'markdown' or 'json'.")

    lines = ["# ChronicleCLI Export", ""]
    for entry in reversed(entries):
        lines.extend(
            [
                f"## {entry['title']}",
                "",
                f"- **ID:** `{entry['id']}`",
                f"- **Created:** {entry['created_at']}",
                f"- **Updated:** {entry['updated_at']}",
                f"- **Mood:** {entry.get('mood') or '—'}",
                f"- **Tags:** {', '.join(entry.get('tags', [])) or '—'}",
                "",
                entry.get("content", ""),
                "",
                "---",
                "",
            ]
        )
    output.write_text("\n".join(lines), encoding="utf-8")
    return output


def add_entry_to_file(entry_obj: dict[str, Any], entries_file: str | None = None) -> None:
    from .config import load_settings

    if entries_file:
        path = Path(entries_file).expanduser().resolve()
        settings = load_settings(path.parent)
        store = JournalStore(settings)
    else:
        store = JournalStore()
    store.ensure()
    add_entry(
        store,
        title=str(entry_obj.get("title", entry_obj.get("Title", "Untitled"))),
        content=str(entry_obj.get("content", entry_obj.get("Entry", ""))),
        tags=entry_obj.get("tags") or [],
        mood=entry_obj.get("mood"),
    )


def search_entries_legacy(keyword: str, store: JournalStore | None = None) -> list[dict[str, Any]]:
    return search_entries(store or JournalStore(), keyword)


__all__ = [
    "AmbiguousEntry",
    "EntryNotFound",
    "StorageError",
    "add_entry",
    "add_entry_to_file",
    "delete_entry",
    "export_entries",
    "journal_stats",
    "list_entries",
    "resolve_entry",
    "search_entries",
    "update_entry",
]
