"""Durable JSON storage with migrations, backups, and atomic writes."""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import uuid
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import Settings, load_settings

SCHEMA_VERSION = 1
MAX_AUTOMATIC_BACKUPS = 10
LEGACY_TIMESTAMP_FORMAT = "%m/%d/%Y @ %I:%M:%S %p"


class StorageError(RuntimeError):
    """Raised when ChronicleCLI cannot safely read or write its journal."""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def empty_state() -> dict[str, Any]:
    return {"schema_version": SCHEMA_VERSION, "entries": []}


def _normalize_timestamp(value: Any) -> str:
    if isinstance(value, str) and value.strip():
        raw = value.strip()
        try:
            parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        except ValueError:
            try:
                parsed = datetime.strptime(raw, LEGACY_TIMESTAMP_FORMAT).replace(tzinfo=timezone.utc)
                return parsed.isoformat(timespec="seconds").replace("+00:00", "Z")
            except ValueError:
                return raw
    return utc_now()


def normalize_entry(raw: Any) -> dict[str, Any] | None:
    """Normalize current and legacy entry shapes into the v1 schema."""
    if not isinstance(raw, dict):
        return None

    title = str(raw.get("title", raw.get("Title", "Untitled"))).strip() or "Untitled"
    content = str(raw.get("content", raw.get("Entry", ""))).strip()
    entry_id = str(raw.get("id") or uuid.uuid4())
    created_at = _normalize_timestamp(raw.get("created_at", raw.get("timestamp")))
    updated_at = _normalize_timestamp(raw.get("updated_at", created_at))

    tags_value = raw.get("tags", [])
    if isinstance(tags_value, str):
        tags = [part.strip() for part in tags_value.split(",") if part.strip()]
    elif isinstance(tags_value, list):
        tags = [str(tag).strip() for tag in tags_value if str(tag).strip()]
    else:
        tags = []
    tags = list(dict.fromkeys(tags))

    mood_value = raw.get("mood")
    mood = str(mood_value).strip() if mood_value not in (None, "") else None

    return {
        "id": entry_id,
        "title": title,
        "content": content,
        "created_at": created_at,
        "updated_at": updated_at,
        "tags": tags,
        "mood": mood,
    }


def normalize_state(raw: Any) -> tuple[dict[str, Any], bool]:
    """Return normalized state and whether a migration/repair occurred."""
    migrated = False
    if isinstance(raw, list):
        entries_raw = raw
        migrated = True
    elif isinstance(raw, dict):
        entries_raw = raw.get("entries", [])
        if raw.get("schema_version") != SCHEMA_VERSION:
            migrated = True
    else:
        return empty_state(), True

    if not isinstance(entries_raw, list):
        entries_raw = []
        migrated = True

    entries: list[dict[str, Any]] = []
    for item in entries_raw:
        normalized = normalize_entry(item)
        if normalized is not None:
            entries.append(normalized)
            if normalized != item:
                migrated = True
        else:
            migrated = True

    return {"schema_version": SCHEMA_VERSION, "entries": entries}, migrated


class JournalStore:
    """Persistence boundary for ChronicleCLI journal entries."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or load_settings()

    @property
    def path(self) -> Path:
        return self.settings.entries_file

    def ensure(self) -> Path:
        self.settings.data_dir.mkdir(parents=True, exist_ok=True)
        self.settings.backup_dir.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._atomic_write(empty_state())
        else:
            self.load_state(persist_migrations=True)
        return self.path

    def load_state(self, *, persist_migrations: bool = True) -> dict[str, Any]:
        if not self.path.exists():
            self.ensure()
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise StorageError(f"Could not read journal data from {self.path}: {exc}") from exc

        state, migrated = normalize_state(raw)
        if migrated and persist_migrations:
            self.save_state(state)
        return state

    def save_state(self, state: dict[str, Any], *, create_backup: bool = True) -> None:
        normalized, _ = normalize_state(deepcopy(state))
        self.settings.data_dir.mkdir(parents=True, exist_ok=True)
        self.settings.backup_dir.mkdir(parents=True, exist_ok=True)
        if create_backup and self.path.exists() and self.path.stat().st_size:
            self.backup()
        self._atomic_write(normalized)
        self._prune_backups()

    def _atomic_write(self, payload: dict[str, Any]) -> None:
        self.settings.data_dir.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(
            prefix=".entries.", suffix=".tmp", dir=str(self.settings.data_dir)
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, indent=2, ensure_ascii=False)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_name, self.path)
        except Exception as exc:
            try:
                os.unlink(temp_name)
            except OSError:
                pass
            raise StorageError(f"Could not write journal data to {self.path}: {exc}") from exc

    def backup(self, destination: Path | None = None) -> Path:
        self.settings.backup_dir.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.ensure()
        destination = destination or (
            self.settings.backup_dir
            / f"entries-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')}.json"
        )
        destination = destination.expanduser().resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copy2(self.path, destination)
        except OSError as exc:
            raise StorageError(f"Could not create backup at {destination}: {exc}") from exc
        return destination

    def _prune_backups(self, keep: int = MAX_AUTOMATIC_BACKUPS) -> None:
        backups = sorted(
            self.settings.backup_dir.glob("entries-*.json"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )
        for old in backups[keep:]:
            try:
                old.unlink()
            except OSError:
                pass

    def list_entries(self) -> list[dict[str, Any]]:
        entries = self.load_state()["entries"]
        return sorted(entries, key=lambda item: str(item.get("created_at", "")), reverse=True)
