"""Compatibility helpers and small utility functions."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from .config import load_settings
from .storage import JournalStore


def current_datetime() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def check_entries_dir() -> str:
    return str(JournalStore().ensure())


def search(keyword: str):
    from .handlers import search_entries

    return search_entries(JournalStore(), keyword)


def entries_file() -> Path:
    return load_settings().entries_file
