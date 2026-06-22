from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

import click
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from daily_brief.adapters.gmail import GmailAdapter
from daily_brief.adapters.calendar import CalendarAdapter
from daily_brief.adapters.tasks import TasksAdapter
from daily_brief.adapters.chat import ChatAdapter
from daily_brief.aggregator import aggregate
from daily_brief.cache import Cache
from daily_brief.config import load_config
from daily_brief.formatter import render, render_markdown
from daily_brief.google_auth import get_credentials
from daily_brief.models import BriefItem
from daily_brief.notifier import notify
from daily_brief.summarizer import summarize

logger = logging.getLogger("daily_brief")


def _validate_config(config: dict, config_dir: Path) -> None:
    creds_file = config_dir / config["credentials_file"]
    if not creds_file.exists():
        click.echo(
            f"[!] Missing {creds_file}. Download it from Google Cloud Console "
            f"and place it in {config_dir}/",
            err=True,
        )
        sys.exit(1)


def _save_history(summary, profile: str, config_dir: Path) -> None:
    if summary.total == 0:
        return
    logs_dir = config_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    suffix = f".{profile}" if profile else ""
    filename = f"brief_{timestamp}{suffix}.md"
    filepath = logs_dir / filename
    md = render_markdown(summary)
    filepath.write_text(md, encoding="utf-8")
    logger.debug("Saved history to %s", filepath)


@click.group()
@click.option("--config", "config_path", default=None, help="Path to config file")
@click.option("--profile", "-p", default=None, help="Config profile (e.g. work, weekend)")
@click.option("--debug/--no-debug", default=False, help="Enable debug logging")
@click.pass_context
def cli(ctx: click.Context, config_path: str | None, profile: str | None, debug: bool) -> None:
    ctx.ensure_object(dict)
    level = logging.DEBUG if debug else logging.WARNING
    logging.basicConfig(level=level, format="%(levelname)s: %(message)s", stream=sys.stderr)
    ctx.obj["config"] = load_config(config_path, profile=profile)
    ctx.obj["profile"] = profile
    ctx.obj["debug"] = debug


@cli.command()
@click.option("--gmail/--no-gmail", default=None, help="Include Gmail section")
@click.option("--calendar/--no-calendar", default=None, help="Include Calendar section")
@click.option("--tasks/--no-tasks", default=None, help="Include Tasks section")
@click.option("--chat/--no-chat", default=None, help="Include Chat section")
@click.option("--output", "-o", type=click.Choice(["text", "json", "standup", "md"]), default="text", help="Output format")
@click.option("--dry-run", is_flag=True, help="Show what would run without connecting to APIs")
@click.option("--note", "notes", multiple=True, help="Add a manual note (repeatable)")
@click.pass_context
def brief(ctx: click.Context, gmail: bool | None, calendar: bool | None,
          tasks: bool | None, chat: bool | None, output: str,
          dry_run: bool, notes: tuple[str, ...]) -> None:
    """Generate the daily briefing."""
    config = ctx.obj["config"]
    config_dir = Path(config.get("_config_dir", "."))
    debug = ctx.obj.get("debug", False)

    _validate_config(config, config_dir)

    services_cfg = config.get("services", {})

    enabled: dict[str, bool] = {
        "gmail":    gmail    if gmail is not None    else services_cfg.get("gmail", True),
        "calendar": calendar if calendar is not None else services_cfg.get("calendar", True),
        "tasks":    tasks    if tasks is not None    else services_cfg.get("tasks", True),
        "chat":     chat     if chat is not None     else services_cfg.get("chat", False),
    }

    if not any(enabled.values()):
        click.echo("No services enabled. Adjust flags or config.yaml")
        return

    if dry_run:
        click.echo(f"Would run brief with:")
        click.echo(f"  Profile: {ctx.obj.get('profile') or 'default'}")
        click.echo(f"  Output: {output}")
        for name, on in enabled.items():
            click.echo(f"  {name}: {'ON' if on else 'OFF'}")
        if notes:
            click.echo(f"  Manual notes: {len(notes)}")
        return

    logger.debug("Loading credentials from %s", config_dir)
    creds_path = str(config_dir / config["credentials_file"])
    token_path = str(config_dir / config["token_file"])
    creds = get_credentials(creds_path, token_path)

    profile = ctx.obj.get("profile", "")
    db_name = f"brief_cache{'.' + profile if profile else ''}.db"
    cache_cfg = config.get("cache", {})
    cache = Cache(
        db_path=str(config_dir / cache_cfg.get("db_file", db_name)),
        max_age_days=cache_cfg.get("max_age_days", 7),
    )
    cache.prune()

    adapters = {
        "gmail":    GmailAdapter(config, creds)    if enabled["gmail"]    else None,
        "calendar": CalendarAdapter(config, creds) if enabled["calendar"] else None,
        "tasks":    TasksAdapter(config, creds)    if enabled["tasks"]    else None,
        "chat":     ChatAdapter(config, creds)     if enabled["chat"]     else None,
    }

    all_items: dict[str, list] = {}
    active_adapters = [(n, a) for n, a in adapters.items() if a is not None]

    if debug:
        for name, adapter in active_adapters:
            logger.debug("Fetching %s...", name)
            try:
                fetched = adapter.fetch()
                logger.debug("  %s: %d items", name, len(fetched))
                if name == "tasks":
                    all_items[name] = fetched
                else:
                    all_items[name] = cache.filter_new(fetched)
            except Exception as exc:
                logger.debug("  %s: error — %s", name, exc)
                all_items[name] = []
                click.echo(f"[!] {adapter.section_title}: error — {exc}", err=True)
    else:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            transient=True,
        ) as progress:
            fetch_task = progress.add_task("Fetching...", total=len(active_adapters))
            for name, adapter in active_adapters:
                progress.update(fetch_task, description=f"Fetching {name}...")
                try:
                    fetched = adapter.fetch()
                    if name == "tasks":
                        all_items[name] = fetched
                    else:
                        all_items[name] = cache.filter_new(fetched)
                except Exception as exc:
                    all_items[name] = []
                    click.echo(f"[!] {adapter.section_title}: error — {exc}", err=True)
                progress.advance(fetch_task)

    today = datetime.now(timezone.utc).date().isoformat()
    for note in notes:
        all_items.setdefault("notes", []).append(BriefItem(
            source="note",
            title=note,
            subtitle="",
            priority="medium",
            timestamp=today,
        ))

    if output == "json":
        result = {}
        for name, items in all_items.items():
            result[name] = [
                {"title": i.title, "subtitle": i.subtitle,
                 "priority": i.priority, "timestamp": i.timestamp,
                 "link": i.link}
                for i in items
            ]
        click.echo(json.dumps(result, indent=2, ensure_ascii=False))
        return

    output_cfg = config.get("output", {})
    day_split = True if output in ("standup", "md") else output_cfg.get("day_split", True)

    summary = aggregate(
        all_items,
        group_by=output_cfg.get("group_by", "service"),
        show_empty=output_cfg.get("show_empty_sections", False),
        day_split=day_split,
    )

    if output == "md":
        click.echo(render_markdown(summary))
        _save_history(summary, profile, config_dir)
        return

    style = output_cfg.get("style", "auto")
    if output == "standup":
        style = "standup"

    llm_summary = None
    if config.get("llm") and summary.total > 0:
        llm_summary = summarize(summary, config)

    render(summary, style=style, llm_summary=llm_summary)

    _save_history(summary, profile, config_dir)

    if output_cfg.get("notify", False):
        notify(summary)


@cli.command()
@click.pass_context
def setup(ctx: click.Context) -> None:
    """Interactive setup wizard."""
    from daily_brief.setup_wizard import run
    config = ctx.obj["config"]
    project_dir = Path(config.get("_config_dir", "."))
    run(project_dir)


if __name__ == "__main__":
    cli()
