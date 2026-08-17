"""Rich terminal presentation for ChronicleCLI."""
from __future__ import annotations

import json
from typing import Any

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

console = Console()
ACCENT = "bright_cyan"
SECONDARY = "bright_magenta"
MUTED = "grey70"


def short_id(entry: dict[str, Any]) -> str:
    return str(entry.get("id", ""))[:8]


def render_entries(entries: list[dict[str, Any]], *, title: str = "Journal entries") -> None:
    if not entries:
        console.print(Panel("No entries matched.", title=title, border_style=MUTED))
        return
    table = Table(title=title, box=box.ROUNDED, header_style=f"bold {ACCENT}")
    table.add_column("ID", style=SECONDARY, no_wrap=True)
    table.add_column("When", style=MUTED, no_wrap=True)
    table.add_column("Title", style="bold white")
    table.add_column("Mood", no_wrap=True)
    table.add_column("Tags", style=MUTED)
    for entry in entries:
        table.add_row(
            short_id(entry),
            str(entry.get("created_at", "")),
            str(entry.get("title", "")),
            str(entry.get("mood") or "—"),
            ", ".join(entry.get("tags", [])) or "—",
        )
    console.print(table)


def render_entry(entry: dict[str, Any]) -> None:
    metadata = Text()
    metadata.append(f"ID {short_id(entry)}", style=SECONDARY)
    metadata.append("  •  ", style=MUTED)
    metadata.append(str(entry.get("created_at", "")), style=MUTED)
    if entry.get("mood"):
        metadata.append("  •  ", style=MUTED)
        metadata.append(f"mood: {entry['mood']}", style=ACCENT)
    if entry.get("tags"):
        metadata.append("\n")
        metadata.append("#" + " #".join(entry["tags"]), style=MUTED)
    body = Text(str(entry.get("content", "")) or "(empty entry)")
    console.print(
        Panel.fit(
            Text.assemble(metadata, "\n\n", body),
            title=f"[bold]{entry.get('title', 'Untitled')}[/bold]",
            border_style=ACCENT,
            padding=(1, 2),
        )
    )


def render_stats(stats: dict[str, Any]) -> None:
    table = Table(box=box.SIMPLE_HEAVY, show_header=False)
    table.add_column(style=MUTED)
    table.add_column(style="bold white")
    table.add_row("Entries", str(stats["entries"]))
    table.add_row("Newest", str(stats.get("newest") or "—"))
    table.add_row("Oldest", str(stats.get("oldest") or "—"))
    table.add_row("Top tags", ", ".join(f"{k} ({v})" for k, v in list(stats.get("tags", {}).items())[:5]) or "—")
    table.add_row("Moods", ", ".join(f"{k} ({v})" for k, v in stats.get("moods", {}).items()) or "—")
    table.add_row("Storage", str(stats.get("storage_file", "")))
    console.print(Panel(table, title="Chronicle health", border_style=SECONDARY))


def render_json(payload: Any) -> None:
    console.print_json(json.dumps(payload, ensure_ascii=False))


def success(message: str) -> None:
    console.print(f"[bold green]✓[/bold green] {message}")


def warning(message: str) -> None:
    console.print(f"[bold yellow]![/bold yellow] {message}")
