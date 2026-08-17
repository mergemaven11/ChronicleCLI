# ChronicleCLI

> **A production-minded Python CLI designed to demonstrate Platform Engineering fundamentals: automation, configuration, reliability, packaging, containers, diagnostics, and CI/CD.**

ChronicleCLI uses a personal journal as the workload, but the engineering focus is the platform around it. The project is intentionally designed like an operational tool: it has predictable configuration, machine-readable interfaces, health diagnostics, durable persistence, schema migration, backups, installable packaging, container support, and a gated CI pipeline.

The goal is not simply to build CRUD in Python. The goal is to show how a small application can be made **reliable, automatable, observable through diagnostics, portable, and safe to operate**.

---

## Platform Engineering focus

ChronicleCLI demonstrates several concerns that show up in real platform and infrastructure work:

| Platform concern | ChronicleCLI implementation |
| --- | --- |
| **Automation interfaces** | Human-friendly Rich output plus `--json` for scripts, pipelines, and tooling |
| **Configuration management** | OS-aware defaults with `CHRONICLE_DATA_DIR` and `CHRONICLE_LOG_LEVEL` overrides |
| **Reliability** | Atomic same-filesystem writes using temporary files and `os.replace` |
| **Recovery** | Bounded rolling backups plus explicit point-in-time backups |
| **Health checks** | `chronicle doctor` validates runtime, storage, readability, and writability |
| **Backward compatibility** | Versioned storage schema with migration from the original ChronicleCLI format |
| **Artifact management** | Installable Python package with a real `chronicle` console command |
| **Containerization** | Docker image with persistent `/data` storage |
| **CI/CD** | Python version matrix, test gates, package build, container build, and smoke tests |
| **Developer experience** | Makefile workflows, editable install, deterministic CLI commands, architecture docs |
| **Failure semantics** | Non-zero exit behavior for failed diagnostics and operational errors |

See [`docs/architecture.md`](docs/architecture.md) for the design rationale and failure boundaries.

---

## Architecture

ChronicleCLI separates presentation, business logic, persistence, and configuration so the same core behavior can support both interactive use and automation.

```text
┌─────────────────────────────────────┐
│          Typer CLI + Rich UX        │
│        cli/app.py + cli/ui.py       │
└──────────────────┬──────────────────┘
                   │
┌──────────────────▼──────────────────┐
│         Journal business logic      │
│          cli/handlers.py            │
└──────────────────┬──────────────────┘
                   │
┌──────────────────▼──────────────────┐
│       Durable persistence layer     │
│          cli/storage.py             │
│                                     │
│ schema migration • atomic writes    │
│ rolling backups  • validation       │
└──────────────────┬──────────────────┘
                   │
┌──────────────────▼──────────────────┐
│       Runtime configuration         │
│           cli/config.py             │
│                                     │
│ OS defaults • environment overrides │
└─────────────────────────────────────┘
```

This separation is deliberate. A platform-oriented CLI should not couple terminal rendering to state management or persistence behavior.

---

## Operational characteristics

### Durable writes

Journal mutations do not overwrite the active data file in place. ChronicleCLI writes to a temporary file on the same filesystem and then replaces the original with `os.replace`.

That reduces the chance of leaving a partially written JSON document if a write is interrupted.

### Backups and recovery

Mutating operations maintain bounded rolling backups. You can also create an explicit point-in-time backup:

```bash
chronicle backup
chronicle backup --output ./backup/entries.json
```

### Versioned schema and migration

Older ChronicleCLI versions stored a bare JSON list and fields such as `Title`, `Entry`, and `timestamp`.

The current persistence layer can read that legacy format, normalize it into the versioned schema, and write future changes using the new format.

This provides a small but concrete example of **backward-compatible data migration**.

### Health diagnostics

`doctor` acts as an application health check:

```bash
chronicle doctor
```

It checks the effective runtime and storage environment, including:

- Python compatibility
- data-directory availability
- data-directory writability
- journal readability
- effective storage path

For automation:

```bash
chronicle doctor --json
```

A failed health check exits non-zero so it can participate in shell scripts, CI jobs, container probes, or deployment validation.

---

## Automation-first CLI design

ChronicleCLI supports two consumers at the same time:

1. **Humans** get Rich tables, panels, colors, prompts, and short IDs.
2. **Automation** gets deterministic commands, JSON output, explicit flags, and meaningful exit behavior.

Examples:

```bash
chronicle list --json
chronicle search docker --json
chronicle stats --json
chronicle config --json
chronicle doctor --json
```

That means downstream tooling does not need to scrape decorative terminal output.

Example with `jq`:

```bash
chronicle stats --json | jq '.entries'
```

---

## CI/CD pipeline

ChronicleCLI consolidates validation into a single GitHub Actions pipeline with explicit dependencies between stages.

```text
                ┌─────────────────┐
                │   Pull Request  │
                └────────┬────────┘
                         │
              ┌──────────▼──────────┐
              │ Python Test Matrix  │
              │ 3.10 • 3.11 • 3.12 │
              └──────────┬──────────┘
                         │
               ┌─────────┴─────────┐
               │                   │
      ┌────────▼────────┐  ┌───────▼────────┐
      │ Package Build   │  │ Container Build│
      │ wheel + sdist   │  │ + smoke test   │
      └─────────────────┘  └────────────────┘
```

The workflow validates:

- Python 3.10, 3.11, and 3.12 compatibility
- syntax compilation
- unit tests
- installed CLI smoke behavior
- Python wheel and source-distribution construction
- Docker image construction
- containerized CLI smoke behavior

Concurrency cancellation prevents obsolete runs from consuming unnecessary CI time when newer commits replace them.

---

## Containerization

Build the image locally:

```bash
docker build -t chroniclecli:local .
```

Run a health check:

```bash
docker run --rm \
  -v chronicle-data:/data \
  chroniclecli:local doctor
```

Create data inside a persistent Docker volume:

```bash
docker run --rm \
  -v chronicle-data:/data \
  chroniclecli:local add \
  --title "Container lifecycle test" \
  --content "Journal state persists outside the container filesystem" \
  --tag platform
```

The `/data` volume separates persistent application state from the ephemeral container lifecycle.

---

## Configuration

ChronicleCLI uses per-user application data directories by default rather than writing runtime state into the repository.

| Platform | Default data directory |
| --- | --- |
| Linux | `$XDG_DATA_HOME/chronicle-cli` or `~/.local/share/chronicle-cli` |
| macOS | `~/Library/Application Support/ChronicleCLI` |
| Windows | `%APPDATA%\ChronicleCLI` |

Environment variables allow the same binary to run cleanly across laptops, CI runners, containers, and test environments:

```bash
export CHRONICLE_DATA_DIR=/srv/chronicle
export CHRONICLE_LOG_LEVEL=INFO
```

Inspect the resolved runtime configuration:

```bash
chronicle config
chronicle config --json
```

---

## Quick start

### Poetry

```bash
git clone https://github.com/mergemaven11/ChronicleCLI.git
cd ChronicleCLI
poetry install
poetry run chronicle --help
```

### Standard Python environment

```bash
git clone https://github.com/mergemaven11/ChronicleCLI.git
cd ChronicleCLI
python -m venv .venv
```

Activate the environment:

```bash
# Windows PowerShell
.\.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate
```

Install ChronicleCLI:

```bash
python -m pip install -e .
chronicle --help
```

The project remains compatible with the original source-checkout entry point:

```bash
python journal.py --help
```

---

## Command surface

```text
chronicle add
chronicle list
chronicle view <id>
chronicle search <query>
chronicle edit <id>
chronicle delete <id>
chronicle stats
chronicle backup
chronicle export
chronicle config
chronicle doctor
```

### Add

```bash
chronicle add \
  --title "Incident review" \
  --content "Traced a container networking issue to an incorrect route" \
  --tag docker \
  --tag networking \
  --mood focused
```

For longer notes, use your configured terminal editor:

```bash
chronicle add --title "Postmortem notes" --editor
```

### List and filter

```bash
chronicle list
chronicle list --limit 5
chronicle list --tag platform
chronicle list --mood focused
```

### Search

```bash
chronicle search docker
chronicle search "health check" --tag platform
```

Search covers titles, content, tags, mood, and timestamps.

### Edit

```bash
chronicle edit a1b2c3d4 --mood proud --tag linux
chronicle edit a1b2c3d4 --editor
chronicle edit a1b2c3d4 --replace-tags --tag platform --tag reliability
```

### Delete

Interactive deletion requires confirmation:

```bash
chronicle delete a1b2c3d4
```

Explicit automation can bypass the prompt:

```bash
chronicle delete a1b2c3d4 --yes
```

### Export

Human-readable Markdown:

```bash
chronicle export --format markdown --output journal.md
```

Machine-readable JSON:

```bash
chronicle export --format json --output journal.json
```

---

## Developer workflow

Common development tasks are exposed through the Makefile:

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

Compile the source tree:

```bash
python -m compileall -q cli journal.py
```

---

## What this project demonstrates

ChronicleCLI is intentionally scoped small enough that the operational decisions remain visible in the codebase.

The project demonstrates how I approach platform-oriented software:

- design CLIs for **both people and automation**
- make configuration **explicit and environment-aware**
- build **health checks** that external systems can consume
- protect state with **atomic writes and recovery paths**
- preserve compatibility through **schema migration**
- package software as a **reproducible artifact**
- isolate runtime dependencies with **containers**
- use **CI gates** before package and container production
- separate application concerns so components can evolve independently
- document operational decisions and failure boundaries, not only features

The journal itself is intentionally simple. The platform engineering around it is the portfolio story.

---

## License

MIT
