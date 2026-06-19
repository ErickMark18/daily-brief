from __future__ import annotations

import click
from pathlib import Path

from daily_brief.adapters.gmail import GmailAdapter
from daily_brief.adapters.calendar import CalendarAdapter
from daily_brief.adapters.tasks import TasksAdapter
from daily_brief.adapters.chat import ChatAdapter
from daily_brief.aggregator import aggregate
from daily_brief.cache import Cache
from daily_brief.config import load_config
from daily_brief.formatter import render, render_markdown
from daily_brief.google_auth import get_credentials
from daily_brief.notifier import notify
from daily_brief.summarizer import summarize


@click.group()
@click.option("--config", "config_path", default=None, help="Path to config file")
@click.option("--profile", "-p", default=None, help="Config profile (e.g. work, weekend)")
@click.pass_context
def cli(ctx: click.Context, config_path: str | None, profile: str | None) -> None:
    ctx.ensure_object(dict)
    ctx.obj["config"] = load_config(config_path, profile=profile)
    ctx.obj["profile"] = profile


@cli.command()
@click.option("--gmail/--no-gmail", default=None, help="Include Gmail section")
@click.option("--calendar/--no-calendar", default=None, help="Include Calendar section")
@click.option("--tasks/--no-tasks", default=None, help="Include Tasks section")
@click.option("--chat/--no-chat", default=None, help="Include Chat section")
@click.option("--output", "-o", type=click.Choice(["text", "json", "standup", "md"]), default="text", help="Output format")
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

    config_dir = Path(config.get("_config_dir", "."))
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
    day_split = True if output in ("standup", "md") else output_cfg.get("day_split", True)

    summary = aggregate(
        all_items,
        group_by=output_cfg.get("group_by", "service"),
        show_empty=output_cfg.get("show_empty_sections", False),
        day_split=day_split,
    )

    if output == "md":
        click.echo(render_markdown(summary))
        return

    style = output_cfg.get("style", "auto")
    if output == "standup":
        style = "standup"

    llm_summary = None
    if config.get("llm") and summary.total > 0:
        llm_summary = summarize(summary, config)

    render(summary, style=style, llm_summary=llm_summary)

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
