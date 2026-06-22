from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from daily_brief.aggregator import DailySummary
from daily_brief.models import BriefItem

PRIORITY_COLORS = {"high": "red", "medium": "yellow", "low": "dim"}


def render(summary: DailySummary, style: str = "auto",
           llm_summary: str | None = None) -> None:
    console = Console()

    if style == "standup":
        _render_standup(console, summary)
        return

    if style == "minimal":
        _render_minimal(console, summary)
        return

    _render_header(console, summary, llm_summary)

    if style == "plain":
        _render_plain_sections(console, summary)
    else:
        _render_rich_sections(console, summary)

    if summary.total == 0:
        console.print("\n[dim]✓ Nada pendiente. Buen día.[/dim]")
    else:
        _render_footer(console, summary)


def _render_header(console: Console, summary: DailySummary,
                   llm_summary: str | None = None) -> None:
    date_str = summary.date

    if summary.total == 0:
        status = "[green]✓ Todo al día[/green]"
    elif summary.urgent > 0:
        status = f"[red]⚡ {summary.urgent} urgente(s)[/red]"
    else:
        status = f"[yellow]{summary.total} pendiente(s)[/yellow]"

    body = f"[bold cyan]Daily Brief[/bold cyan] — {date_str}\n{status}"

    if llm_summary and summary.total > 0:
        body += f"\n\n[dim italic]{llm_summary}[/dim italic]"

    console.print()
    console.print(Panel.fit(body, border_style="cyan"))


def _render_rich_sections(console: Console, summary: DailySummary) -> None:
    for section_name, items in summary.sections.items():
        if not items:
            console.print(f"\n[bold]{section_name}[/bold]")
            console.print("  [dim]— vacío —[/dim]")
            continue

        table = Table(show_header=False, padding=(0, 1), box=None)
        table.add_column("icon", width=2)
        table.add_column("content")

        for item in items:
            icon = _priority_icon(item.priority)
            color = PRIORITY_COLORS.get(item.priority, "white")
            line = Text()
            line.append(item.title, style=f"bold {color}")
            if item.subtitle:
                line.append("\n  ", style="dim")
                line.append(item.subtitle, style="dim")
            table.add_row(icon, line)

        console.print(f"\n[bold]{section_name}[/bold]")
        console.print(table)


def _render_plain_sections(console: Console, summary: DailySummary) -> None:
    for section_name, items in summary.sections.items():
        if not items:
            continue
        console.print(f"\n{section_name}")
        for item in items:
            prefix = {"high": "!!", "medium": " •", "low": "  "}.get(item.priority, " •")
            console.print(f"  {prefix} {item.title}")
            if item.subtitle:
                console.print(f"      {item.subtitle}")


def _render_minimal(console: Console, summary: DailySummary) -> None:
    urgent_items = [i for i in _all_items(summary) if i.priority == "high"]
    if not urgent_items:
        console.print("[dim]✓ Nada urgente.[/dim]")
        return
    console.print(f"[bold red]{len(urgent_items)} urgente(s):[/bold red]")
    for item in urgent_items:
        console.print(f"  • [red]{item.title}[/red] — [dim]{item.subtitle}[/dim]")


def _render_standup(console: Console, summary: DailySummary) -> None:
    """Render in daily standup format: Ayer / Hoy / Bloqueos."""
    console.print()
    console.print(Panel.fit(
        f"[bold cyan]Daily Standup[/bold cyan] — {summary.date}",
        border_style="cyan",
    ))

    all_items = _all_items(summary)
    if not all_items:
        console.print("\n[dim]✓ Nada que reportar.[/dim]")
        return

    from daily_brief.aggregator import day_label

    ayer: list[BriefItem] = []
    hoy: list[BriefItem] = []
    for item in all_items:
        dl = day_label(item.timestamp)
        if dl == "Ayer":
            ayer.append(item)
        elif dl == "Hoy":
            hoy.append(item)

    bloqueos = [i for i in all_items if i.priority == "high"]

    _standup_block(console, "📋 Ayer", ayer)
    _standup_block(console, "🎯 Hoy", hoy)
    _standup_block(console, "⚠️  Bloqueos", bloqueos, "red")

    console.print()


def _standup_block(console: Console, title: str, items: list[BriefItem],
                   color: str = "white") -> None:
    console.print(f"\n[bold {color}]{title}[/bold {color}]")
    if not items:
        console.print(f"  [dim]Nada destacable.[/dim]")
        return
    for item in items:
        source_icon = {
            "gmail": "📬", "calendar": "📅",
            "tasks": "✅", "chat": "💬",
            "note": "📝",
        }.get(item.source, "•")
        line = f"  {source_icon} {item.title}"
        if item.subtitle:
            line += f"  [dim]— {item.subtitle}[/dim]"
        console.print(line)


def _render_footer(console: Console, summary: DailySummary) -> None:
    console.print(
        f"\n[dim]━ {summary.total} items  ·  {summary.slice_title}[/dim]"
    )


def _priority_icon(priority: str) -> str:
    return {"high": "[red]●[/red]", "medium": "[yellow]●[/yellow]", "low": "[dim]○[/dim]"}.get(priority, "·")


def render_markdown(summary: DailySummary) -> str:
    """Render briefing as Markdown for export to Obsidian, Notion, etc."""
    lines: list[str] = []

    lines.append(f"# Daily Brief — {summary.date}")
    lines.append("")

    if summary.total == 0:
        lines.append("*✓ Nada pendiente. Buen día.*")
        return "\n".join(lines)

    if summary.urgent > 0:
        lines.append(f"**⚡ {summary.urgent} urgente(s) — {summary.total} total**")
        lines.append("")

    for section_name, items in summary.sections.items():
        if not items:
            continue
        lines.append(f"## {section_name}")
        lines.append("")
        for item in items:
            prefix = {"high": "🔴", "medium": "🟡", "low": "⚪"}.get(item.priority, "•")
            lines.append(f"- {prefix} **{item.title}**")
            if item.subtitle:
                lines.append(f"  *{item.subtitle}*")
            if item.link:
                lines.append(f"  [{item.link}]({item.link})")
        lines.append("")

    lines.append(f"---")
    lines.append(f"*{summary.total} items — {summary.slice_title}*")
    return "\n".join(lines)


def _all_items(summary: DailySummary) -> list[BriefItem]:
    all_items: list[BriefItem] = []
    for items in summary.items.values():
        all_items.extend(items)
    return all_items
