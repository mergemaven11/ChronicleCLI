# ChronicleCLI

**ChronicleCLI** is a modern, local-first terminal journal built to work equally well for a person at a keyboard and for automation around it. It combines a polished Rich/Typer interface with production-minded concerns such as environment-driven configuration, atomic persistence, schema migration, backups, diagnostics, packaging, containerization, and CI validation.

> The journal is the product. The engineering around it is the point.

## Why this project exists

ChronicleCLI started as a small CRUD journal. The current design keeps that simple use case while treating the CLI like a real operational tool: predictable paths, machine-readable output, non-zero failure codes, versioned storage, self-diagnostics, reproducible builds, and explicit failure boundaries.

That makes the repo useful as a **Platform Engineering portfolio project** as well as a personal utility.

## Highlights

### Modern terminal UX

- Rich tables, panels, status messages, and color-coded output.
- Short UUID prefixes so commands stay easy to type.
- `$EDITOR` support for longer journal entries.
- Tags and moods for lightweight organization.
- Human-readable output by default with `--json` for scripts and pipelines.

### Full journal workflow

```text
chronicle add
chronicle list
chronicle view <id>
chronicle search <query>
chronicle edit <id>
chronicle delete <id>
chronicle stats
chronicle export
chronicle backup
```

### Platform-minded behavior

- **OS-aware storage** instead of writing user data into the repository.
- **Environment configuration** with `CHRONICLE_DATA_DIR` and `CHRONICLE_LOG_LEVEL`.
- **Atomic JSON writes** using a same-filesystem temporary file plus `os.replace`.
- **Rolling backups** before mutations and an explicit `backup` command.
- **Versioned storage schema** with transparent migration of the original ChronicleCLI format.
- **Self-diagnostics** through `chronicle doctor`.
- **Installable console command** through Python packaging.
- **Container image** with a persistent `/data` volume.
- **CI matrix** for Python 3.10, 3.11, and 3.12 plus package and container smoke tests.

See [docs/architecture.md](docs/architecture.md) for the design rationale.

## Quick start

### Poetry

```bash
git clone https://github.com/mergemaven11/ChronicleCLI.git
cd ChronicleCLI
poetry install
poetry run chronicle --help
```

### Standard pip

```bash
python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate

python -m pip install -e .
chronicle --help
```

`python journal.py` remains available as a backwards-compatible source checkout entry point.

## Usage

### Add an entry

```bash
chronicle add \
  --title "Incident review" \
  --content "Traced a container networking issue to an incorrect route" \
  --tag docker \
  --tag networking \
  --mood focused
```

Or open your configured terminal editor for the body:

```bash
chronicle add --title "Deep notes" --editor
```

### List and filter

```bash
chronicle list
chronicle list --limit 5
chronicle list --tag platform
chronicle list --mood focused
```

### View by short ID

The list command shows the first eight characters of each UUID. Unique prefixes are accepted:

```bash
chronicle view a1b2c3d4
```

### Search

```bash
chronicle search docker
chronicle search "health check" --tag platform
```

Search includes titles, content, tags, mood, and created timestamps.

### Edit

```bash
chronicle edit a1b2c3d4 --mood proud --tag linux
chronicle edit a1b2c3d4 --editor
chronicle edit a1b2c3d4 --replace-tags --tag platform --tag reliability
```

### Delete safely

```bash
chronicle delete a1b2c3d4
chronicle delete a1b2c3d4 --yes
```

The default path asks for confirmation; `--yes` is available for deliberate automation.

## Automation-friendly JSON

Read-oriented commands can emit JSON instead of terminal UI:

```bash
chronicle list --json
chronicle view a1b2c3d4 --json
chronicle search docker --json
chronicle stats --json
chronicle config --json
chronicle doctor --json
```

Example:

```bash
chronicle stats --json | jq '.entries'
```

## Configuration

ChronicleCLI stores data in a per-user application directory by default:

| Platform | Default data directory |
| --- | --- |
| Linux | `$XDG_DATA_HOME/chronicle-cli` or `~/.local/share/chronicle-cli` |
| macOS | `~/Library/Application Support/ChronicleCLI` |
| Windows | `%APPDATA%\ChronicleCLI` |

Override it when running in containers, CI, test environments, or portable setups:

```bash
export CHRONICLE_DATA_DIR=/srv/chronicle
export CHRONICLE_LOG_LEVEL=INFO
```

Inspect the resolved configuration:

```bash
chronicle config
```

## Diagnostics

`doctor` is ChronicleCLI's CLI equivalent of a health check:

```bash
chronicle doctor
```

It verifies Python compatibility, data-directory existence and writability, journal readability, and reports the effective storage path. The command exits non-zero if a health check fails.

For machine consumption:

```bash
chronicle doctor --json
```

## Backups and export

Every state mutation creates a bounded rolling backup in the configured backup directory. Create an explicit point-in-time backup with:

```bash
chronicle backup
chronicle backup --output ./backup/entries.json
```

Export a human-readable Markdown journal:

```bash
chronicle export --format markdown --output journal.md
```

Or JSON for downstream processing:

```bash
chronicle export --format json --output journal.json
```

## Legacy migration

Older ChronicleCLI versions stored a bare JSON list and used fields such as `Title`, `Entry`, and `timestamp`. The current storage layer accepts that format and normalizes it into the versioned schema automatically. Writes use the new schema after migration.

## Docker

Build locally:

```bash
docker build -t chroniclecli:local .
```

Run with persistent data:

```bash
docker run --rm \
  -v chronicle-data:/data \
  chroniclecli:local doctor
```

Add an entry non-interactively:

```bash
docker run --rm \
  -v chronicle-data:/data \
  chroniclecli:local add \
  --title "Container note" \
  --content "The data volume survived the container lifecycle" \
  --tag platform
```

## Development

Common tasks are available through the Makefile:

```bash
make install
make test
make check
make doctor
make build
make docker-build
```

Run tests directly:

```bash
python -m pytest -q
```

## CI/CD design

The consolidated GitHub Actions workflow validates three separate concerns:

1. **Runtime compatibility** — tests and CLI smoke checks across Python 3.10, 3.11, and 3.12.
2. **Artifact production** — builds the wheel and source distribution after tests pass.
3. **Container reproducibility** — builds the Docker image and smoke-tests the installed CLI.

Concurrency cancellation avoids wasting duplicate work when a branch receives newer pushes.

## Architecture

```text
┌──────────────────────────────┐
│ Typer CLI + Rich UX          │  cli/app.py + cli/ui.py
└──────────────┬───────────────┘
               │
┌──────────────▼───────────────┐
│ Journal business logic       │  cli/handlers.py
└──────────────┬───────────────┘
               │
┌──────────────▼───────────────┐
│ Durable persistence boundary │  cli/storage.py
│ migrations / atomic writes   │
│ backups / schema validation  │
└──────────────┬───────────────┘
               │
┌──────────────▼───────────────┐
│ OS/env configuration         │  cli/config.py
└──────────────────────────────┘
```

The UI is intentionally separate from business and persistence logic so the same core behavior can support both interactive terminal output and machine-readable automation.

## License

MIT
