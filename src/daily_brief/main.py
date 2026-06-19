from __future__ import annotations

import click

from daily_brief.adapters.gmail import GmailAdapter
from daily_brief.adapters.calendar import CalendarAdapter
from daily_brief.adapters.tasks import TasksAdapter
from daily_brief.adapters.chat import ChatAdapter
from daily_brief.aggregator import aggregate
from daily_brief.cache import Cache
from daily_brief.config import load_config
from daily_brief.formatter import render
from daily_brief.google_auth import get_credentials


@click.group()
@click.option("--config", "config_path", default=None, help="Path to config file")
@click.pass_context
def cli(ctx: click.Context, config_path: str | None) -> None:
    ctx.ensure_object(dict)
    ctx.obj["config"] = load_config(config_path)


@cli.command()
@click.option("--gmail/--no-gmail", default=None, help="Include Gmail section")
@click.option("--calendar/--no-calendar", default=None, help="Include Calendar section")
@click.option("--tasks/--no-tasks", default=None, help="Include Tasks section")
@click.option("--chat/--no-chat", default=None, help="Include Chat section")
@click.option("--output", "-o", type=click.Choice(["text", "json"]), default="text", help="Output format")
@click.pass_context
def brief(ctx: click.Context, gmail: bool | None, calendar: bool | None,
          tasks: bool | None, chat: bool | None, output: str) -> None:
    """Generate the daily briefing."""
    config = ctx.obj["config"]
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

    creds = get_credentials(config["credentials_file"], config["token_file"])

    cache_cfg = config.get("cache", {})
    cache = Cache(
        db_path=cache_cfg.get("db_file", "brief_cache.db"),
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
    for name, adapter in adapters.items():
        if adapter is None:
            continue
        try:
            fetched = adapter.fetch()
            all_items[name] = cache.filter_new(fetched)
        except Exception as exc:
            all_items[name] = []
            click.echo(f"[!] {adapter.section_title}: error — {exc}", err=True)

    if output == "json":
        import json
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
    summary = aggregate(
        all_items,
        group_by=output_cfg.get("group_by", "service"),
        show_empty=output_cfg.get("show_empty_sections", False),
        day_split=output_cfg.get("day_split", True),
    )
    render(summary, style=output_cfg.get("style", "auto"))


@cli.command()
@click.pass_context
def setup(ctx: click.Context) -> None:
    """Interactive setup wizard."""
    from pathlib import Path
    from daily_brief.setup_wizard import run
    config = ctx.obj["config"]
    project_dir = Path(config.get("credentials_file", ".")).parent.resolve()
    run(project_dir)


if __name__ == "__main__":
    cli()
