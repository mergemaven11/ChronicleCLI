# ChronicleCLI architecture

ChronicleCLI is deliberately small, but it uses production-minded boundaries that make the project useful as a platform-engineering portfolio sample.

```text
Typer CLI (cli/app.py)
        |
        v
Business logic (cli/handlers.py)
        |
        v
Persistence boundary (cli/storage.py)
        |
        +--> schema normalization / legacy migration
        +--> atomic writes
        +--> rolling local backups
        +--> OS-aware data directory

Presentation (cli/ui.py) is kept separate from command logic so human-readable Rich output and automation-friendly JSON can coexist.
```

## Operational design choices

- **Config via environment:** `CHRONICLE_DATA_DIR` and `CHRONICLE_LOG_LEVEL` support local, containerized, and automated execution.
- **Self diagnostics:** `chronicle doctor` verifies runtime and persistence health without requiring a separate service.
- **Automation output:** core read commands expose `--json`, making the CLI script-friendly.
- **Atomic persistence:** writes are staged in the same filesystem and promoted with `os.replace` to reduce corruption risk.
- **Backups:** mutations create bounded rolling backups, while `chronicle backup` creates an explicit point-in-time copy.
- **Schema migration:** the reader accepts the original list-based data shape and legacy `Title`/`Entry` fields, then normalizes them into the current schema.
- **Packaging:** the app installs a real `chronicle` console command instead of requiring users to execute a source file.
- **CI:** a Python-version matrix validates runtime compatibility, then package and container jobs prove distributability.

## Failure boundaries

Storage failures are converted into `StorageError` and surfaced with non-zero CLI exit codes. Commands that are expected to be used in automation also support JSON output so callers do not need to scrape terminal tables.
