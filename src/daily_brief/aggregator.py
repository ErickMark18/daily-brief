from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime

from daily_brief.models import BriefItem


@dataclass
class DailySummary:
    date: str
    items: dict[str, list[BriefItem]]
    total: int = 0
    urgent: int = 0
    sections: dict[str, list[BriefItem]] = field(default_factory=dict)

    @property
    def slice_title(self) -> str:
        emoji = {"gmail": "📬", "calendar": "📅", "tasks": "✅", "chat": "💬", "note": "📝"}
        source_counts: dict[str, int] = {}
        for items in self.items.values():
            for item in items:
                source_counts[item.source] = source_counts.get(item.source, 0) + 1
        parts: list[str] = []
        for src, count in source_counts.items():
            parts.append(f"{emoji.get(src, '')} {count}")
        return ", ".join(parts) if parts else "nada pendiente"


def day_label(raw_timestamp: str) -> str:
    """Clasifica un timestamp como 'Hoy', 'Ayer', o la fecha formateada."""
    dt = _parse_timestamp(raw_timestamp)
    if dt is None:
        return ""

    local_dt = dt.astimezone()
    today = datetime.now(timezone.utc).astimezone().date()
    item_date = local_dt.date()

    if item_date == today:
        return "Hoy"
    elif item_date == today - date.resolution:
        return "Ayer"
    else:
        return local_dt.strftime("%d/%m")


def _parse_timestamp(raw: str) -> datetime | None:
    if not raw:
        return None

    parsers = [_parse_iso, _parse_email_date, _parse_date_only]
    for parser in parsers:
        dt = parser(raw)
        if dt:
            return dt
    return None


def _parse_iso(raw: str) -> datetime | None:
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None


def _parse_email_date(raw: str) -> datetime | None:
    try:
        return parsedate_to_datetime(raw)
    except (ValueError, TypeError):
        return None


def _parse_date_only(raw: str) -> datetime | None:
    try:
        return datetime.strptime(raw[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return None


def aggregate(
    items_by_service: dict[str, list[BriefItem]],
    group_by: str = "service",
    show_empty: bool = False,
    day_split: bool = True,
) -> DailySummary:
    summary = DailySummary(
        date=date.today().strftime("%A %d de %B"),
        items=items_by_service,
    )

    all_items: list[BriefItem] = []
    for items in items_by_service.values():
        all_items.extend(items)

    summary.total = len(all_items)
    summary.urgent = sum(1 for i in all_items if i.priority == "high")

    label_map = {
        "gmail":    "📬 Correo",
        "calendar": "📅 Calendario",
        "tasks":    "✅ Tareas",
        "chat":     "💬 Chat",
        "note":     "📝 Notas",
    }

    if group_by == "priority":
        groups: dict[str, list[BriefItem]] = {"high": [], "medium": [], "low": []}
        for item in all_items:
            groups[item.priority].append(item)
        summary.sections = {
            label: groups[label]
            for label in ["high", "medium", "low"]
            if groups[label] or show_empty
        }
        return summary

    if day_split:
        for svc, items in items_by_service.items():
            if not items and not show_empty:
                continue
            base = label_map.get(svc, svc)
            by_day: dict[str, list[BriefItem]] = {}
            for item in items:
                dl = day_label(item.timestamp)
                if not dl:
                    dl = "—"
                by_day.setdefault(dl, []).append(item)
            for dl in ["Ayer", "Hoy"]:
                if dl in by_day:
                    summary.sections[f"{base} — {dl}"] = by_day[dl]
            for dl, day_items in by_day.items():
                if dl not in ("Ayer", "Hoy"):
                    summary.sections[f"{base} — {dl}"] = day_items
    else:
        for svc, items in items_by_service.items():
            if items or show_empty:
                summary.sections[label_map.get(svc, svc)] = items

    return summary
