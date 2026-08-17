"""Typer command application for ChronicleCLI."""
from __future__ import annotations

import os
import platform
import sys
from pathlib import Path
from typing import List, Optional

import typer
from rich import box
from rich.panel import Panel
from rich.table import Table

from . import handlers
from .config import ENV_DATA_DIR, ENV_LOG_LEVEL, load_settings
from .storage import JournalStore, StorageError
from .ui import console, render_entries, render_entry, render_json, render_stats, success, warning

__version__ = "0.2.0"

app = typer.Typer(
    name="chronicle",
    help="[bold bright_cyan]ChronicleCLI[/bold bright_cyan] — a local-first terminal journal built for humans and automation.",
    no_args_is_help=True,
    invoke_without_command=True,
    add_completion=True,
    rich_markup_mode="rich",
)


def _store() -> JournalStore:
    store = JournalStore()
    store.ensure()
    return store


def _handle_error(exc: Exception) -> None:
    console.print(f"[bold red]Error:[/bold red] {exc}")
    raise typer.Exit(code=1) from exc


@app.callback()
def root(
    version: bool = typer.Option(False, "--version", help="Show ChronicleCLI version and exit.", is_eager=True),
):
    if version:
        typer.echo(f"ChronicleCLI {__version__}")
        raise typer.Exit()


@app.command()
def add(
    title: Optional[str] = typer.Option(None, "--title", "-t", help="Entry title."),
    content: Optional[str] = typer.Option(None, "--content", "-c", help="Entry content."),
    tag: Optional[List[str]] = typer.Option(None, "--tag", help="Tag; repeat for multiple tags."),
    mood: Optional[str] = typer.Option(None, "--mood", "-m", help="Optional mood label."),
    editor: bool = typer.Option(False, "--editor", "-e", help="Open $EDITOR for the entry body."),
    json_output: bool = typer.Option(False, "--json", help="Emit machine-readable JSON."),
):
    """Create a journal entry."""
    try:
        resolved_title = title or typer.prompt("Title")
        resolved_content = content
        if editor and content is None:
            resolved_content = typer.edit("")
            if resolved_content is None:
                raise typer.Abort()
        if resolved_content is None:
            resolved_content = typer.prompt("Entry")
        entry = handlers.add_entry(
            _store(),
            title=resolved_title,
            content=resolved_content,
            tags=tag,
            mood=mood,
        )
    except (StorageError, OSError, ValueError) as exc:
        _handle_error(exc)
        return
    if json_output:
        render_json(entry)
    else:
        success(f"Saved {entry['title']} ({entry['id'][:8]}).")
        render_entry(entry)


@app.command(name="list")
def list_command(
    limit: int = typer.Option(20, "--limit", "-n", min=0, help="Maximum entries to show."),
    tag: Optional[str] = typer.Option(None, "--tag", help="Filter by exact tag."),
    mood: Optional[str] = typer.Option(None, "--mood", help="Filter by exact mood."),
    json_output: bool = typer.Option(False, "--json", help="Emit machine-readable JSON."),
):
    """List recent entries."""
    try:
        entries = handlers.list_entries(_store(), limit=limit, tag=tag, mood=mood)
    except StorageError as exc:
        _handle_error(exc)
        return
    if json_output:
        render_json(entries)
    else:
        render_entries(entries, title="Recent journal entries")


@app.command()
def view(
    entry_id: str = typer.Argument(..., help="Full entry UUID or unique prefix."),
    json_output: bool = typer.Option(False, "--json", help="Emit machine-readable JSON."),
):
    """View one journal entry."""
    try:
        entry = handlers.resolve_entry(_store(), entry_id)
    except (StorageError, ValueError) as exc:
        _handle_error(exc)
        return
    if json_output:
        render_json(entry)
    else:
        render_entry(entry)


@app.command()
def search(
    query: str = typer.Argument(..., help="Text to search across title, body, tags, mood, and date."),
    tag: Optional[str] = typer.Option(None, "--tag", help="Also require an exact tag."),
    json_output: bool = typer.Option(False, "--json", help="Emit machine-readable JSON."),
):
    """Search journal entries."""
    try:
        entries = handlers.search_entries(_store(), query, tag=tag)
    except StorageError as exc:
        _handle_error(exc)
        return
    if json_output:
        render_json(entries)
    else:
        render_entries(entries, title=f"Search · {query}")


@app.command()
def edit(
    entry_id: str = typer.Argument(..., help="Full entry UUID or unique prefix."),
    title: Optional[str] = typer.Option(None, "--title", "-t"),
    content: Optional[str] = typer.Option(None, "--content", "-c"),
    tag: Optional[List[str]] = typer.Option(None, "--tag", help="Add tags; repeat as needed."),
    replace_tags: bool = typer.Option(False, "--replace-tags", help="Replace all tags with --tag values."),
    mood: Optional[str] = typer.Option(None, "--mood", "-m"),
    clear_mood: bool = typer.Option(False, "--clear-mood"),
    editor: bool = typer.Option(False, "--editor", "-e", help="Open $EDITOR for the body."),
):
    """Update an existing entry."""
    try:
        resolved_content = content
        if editor:
            current = handlers.resolve_entry(_store(), entry_id)
            resolved_content = typer.edit(current.get("content", ""))
            if resolved_content is None:
                raise typer.Abort()
        if all(value is None for value in (title, resolved_content, mood, tag)) and not clear_mood and not replace_tags:
            warning("Nothing to change. Pass an edit option such as --title, --content, --tag, or --mood.")
            raise typer.Exit(code=2)
        entry = handlers.update_entry(
            _store(),
            entry_id,
            title=title,
            content=resolved_content,
            tags=tag,
            mood=mood,
            replace_tags=replace_tags,
            clear_mood=clear_mood,
        )
    except (StorageError, ValueError) as exc:
        _handle_error(exc)
        return
    success(f"Updated {entry['title']} ({entry['id'][:8]}).")
    render_entry(entry)


@app.command()
def delete(
    entry_id: str = typer.Argument(..., help="Full entry UUID or unique prefix."),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation."),
    json_output: bool = typer.Option(False, "--json", help="Emit deleted entry as JSON."),
):
    """Delete an entry, with confirmation by default."""
    try:
        entry = handlers.resolve_entry(_store(), entry_id)
        if not yes and not typer.confirm(f"Delete '{entry['title']}'?"):
            warning("Delete cancelled.")
            raise typer.Exit()
        deleted = handlers.delete_entry(_store(), entry["id"])
    except (StorageError, ValueError) as exc:
        _handle_error(exc)
        return
    if json_output:
        render_json(deleted)
    else:
        success(f"Deleted {deleted['title']} ({deleted['id'][:8]}).")


@app.command()
def stats(
    json_output: bool = typer.Option(False, "--json", help="Emit machine-readable JSON."),
):
    """Show journal usage and storage statistics."""
    try:
        payload = handlers.journal_stats(_store())
    except StorageError as exc:
        _handle_error(exc)
        return
    if json_output:
        render_json(payload)
    else:
        render_stats(payload)


@app.command()
def backup(
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Optional backup destination."),
):
    """Create a point-in-time copy of the journal data."""
    try:
        path = _store().backup(output)
    except StorageError as exc:
        _handle_error(exc)
        return
    success(f"Backup created at {path}")


@app.command(name="export")
def export_command(
    format_name: str = typer.Option("markdown", "--format", "-f", help="markdown or json"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output file path."),
):
    """Export entries for backup, review, or downstream automation."""
    suffix = ".json" if format_name.lower() == "json" else ".md"
    destination = output or Path.cwd() / f"chronicle-export{suffix}"
    try:
        path = handlers.export_entries(_store(), destination, format_name)
    except (StorageError, OSError, ValueError) as exc:
        _handle_error(exc)
        return
    success(f"Exported journal to {path}")


@app.command()
def config(
    json_output: bool = typer.Option(False, "--json", help="Emit machine-readable JSON."),
):
    """Show effective runtime configuration."""
    settings = load_settings()
    payload = {
        "data_dir": str(settings.data_dir),
        "entries_file": str(settings.entries_file),
        "backup_dir": str(settings.backup_dir),
        "log_level": settings.log_level,
        "environment": {
            ENV_DATA_DIR: os.getenv(ENV_DATA_DIR),
            ENV_LOG_LEVEL: os.getenv(ENV_LOG_LEVEL),
        },
    }
    if json_output:
        render_json(payload)
        return
    table = Table(title="Effective configuration", box=box.ROUNDED)
    table.add_column("Setting", style="bright_cyan")
    table.add_column("Value")
    table.add_row("Data directory", payload["data_dir"])
    table.add_row("Journal file", payload["entries_file"])
    table.add_row("Backup directory", payload["backup_dir"])
    table.add_row("Log level", payload["log_level"])
    console.print(table)


@app.command()
def doctor(
    json_output: bool = typer.Option(False, "--json", help="Emit machine-readable JSON."),
):
    """Run self-diagnostics for storage, configuration, and runtime health."""
    settings = load_settings()
    checks: list[dict[str, object]] = []
    store = JournalStore(settings)
    try:
        path = store.ensure()
        state = store.load_state()
        checks.append({"check": "journal-readable", "ok": True, "detail": f"{len(state['entries'])} entries"})
    except Exception as exc:
        path = settings.entries_file
        checks.append({"check": "journal-readable", "ok": False, "detail": str(exc)})

    checks.extend(
        [
            {"check": "data-dir-exists", "ok": settings.data_dir.exists(), "detail": str(settings.data_dir)},
            {"check": "data-dir-writable", "ok": os.access(settings.data_dir, os.W_OK), "detail": str(settings.data_dir)},
            {"check": "python", "ok": sys.version_info >= (3, 10), "detail": platform.python_version()},
        ]
    )
    payload = {
        "ok": all(bool(item["ok"]) for item in checks),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "journal": str(path),
        "checks": checks,
    }
    if json_output:
        render_json(payload)
    else:
        table = Table(title="Chronicle doctor", box=box.ROUNDED)
        table.add_column("Check")
        table.add_column("Status")
        table.add_column("Detail")
        for item in checks:
            status = "[green]PASS[/green]" if item["ok"] else "[red]FAIL[/red]"
            table.add_row(str(item["check"]), status, str(item["detail"]))
        console.print(Panel(table, border_style="bright_magenta"))
    if not payload["ok"]:
        raise typer.Exit(code=1)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
