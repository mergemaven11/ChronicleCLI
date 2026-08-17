"""Runtime configuration for ChronicleCLI."""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

APP_NAME = "ChronicleCLI"
ENV_DATA_DIR = "CHRONICLE_DATA_DIR"
ENV_LOG_LEVEL = "CHRONICLE_LOG_LEVEL"


def default_data_dir() -> Path:
    """Return an OS-appropriate per-user data directory."""
    override = os.getenv(ENV_DATA_DIR)
    if override:
        return Path(override).expanduser().resolve()

    home = Path.home()
    if sys.platform == "win32":
        root = Path(os.getenv("APPDATA", home / "AppData" / "Roaming"))
        return root / APP_NAME
    if sys.platform == "darwin":
        return home / "Library" / "Application Support" / APP_NAME

    xdg_data_home = os.getenv("XDG_DATA_HOME")
    root = Path(xdg_data_home).expanduser() if xdg_data_home else home / ".local" / "share"
    return root / "chronicle-cli"


@dataclass(frozen=True)
class Settings:
    """Resolved ChronicleCLI runtime settings."""

    data_dir: Path
    entries_file: Path
    backup_dir: Path
    log_level: str


def load_settings(data_dir: Path | None = None) -> Settings:
    resolved = (data_dir or default_data_dir()).expanduser().resolve()
    return Settings(
        data_dir=resolved,
        entries_file=resolved / "entries.json",
        backup_dir=resolved / "backups",
        log_level=os.getenv(ENV_LOG_LEVEL, "WARNING").upper(),
    )
