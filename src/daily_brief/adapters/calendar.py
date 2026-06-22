from __future__ import annotations

from datetime import datetime, timedelta, timezone

from google.oauth2.credentials import Credentials

from daily_brief.adapters.base import BaseAdapter
from daily_brief.models import BriefItem


class CalendarAdapter(BaseAdapter):
    service_name = "calendar"
    section_title = "📅 Calendario"

    def __init__(self, config: dict, credentials: Credentials):
        super().__init__(config, credentials)
        self.cfg = config.get("calendar", {})
        self.days_start = self.cfg.get("look_ahead_days_start", 0)
        self.days_end = self.cfg.get("look_ahead_days_end", 7)
        self.highlight_conflicts = self.cfg.get("highlight_conflicts", True)
        self.work_start = self.cfg.get("working_hours_start", "09:00")
        self.work_end = self.cfg.get("working_hours_end", "18:00")

    def fetch(self) -> list[BriefItem]:
        with self._service("calendar", "v3") as service:
            now = datetime.now(timezone.utc)
            time_min = (now + timedelta(days=self.days_start)).replace(
                hour=0, minute=0, second=0, microsecond=0,
            ).isoformat()
            time_max = (now + timedelta(days=self.days_end)).replace(
                hour=23, minute=59, second=59, microsecond=0,
            ).isoformat()

            results = service.events().list(
                calendarId="primary",
                timeMin=time_min,
                timeMax=time_max,
                singleEvents=True,
                orderBy="startTime",
                maxResults=50,
            ).execute()

            events = results.get("items", [])
            items: list[BriefItem] = []

            for event in events:
                if "date" in event.get("start", {}):
                    start = event["start"]["date"]
                    end = event.get("end", {}).get("date", start)
                    is_all_day = True
                else:
                    start = event["start"].get("dateTime", "")
                    end = event["end"].get("dateTime", "")
                    is_all_day = False

                time_str = self._format_time(start, end, is_all_day)
                location = event.get("location", "")
                location_str = f" — {location}" if location else ""

                items.append(BriefItem(
                    source="calendar",
                    title=event.get("summary", "(sin título)"),
                    subtitle=f"{time_str}{location_str}",
                    priority="medium",
                    timestamp=start,
                    link=event.get("htmlLink", ""),
                    metadata={
                        "id": event["id"],
                        "start": start,
                        "end": end,
                        "all_day": is_all_day,
                    },
                ))

            if self.highlight_conflicts and len(events) > 1:
                self._mark_conflicts(items)

        return items

    @staticmethod
    def _format_time(start: str, end: str, all_day: bool) -> str:
        if all_day:
            return f"{start} (todo el día)"

        def short(iso_str: str) -> str:
            try:
                dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
                local = dt.astimezone()
                return local.strftime("%H:%M")
            except (ValueError, TypeError):
                return iso_str

        return f"{short(start)} - {short(end)}"

    def _mark_conflicts(self, items: list[BriefItem]) -> None:
        events_list = [
            (i, item) for i, item in enumerate(items)
            if item.metadata.get("all_day") is False
        ]
        for i in range(len(events_list) - 1):
            idx_a, a = events_list[i]
            idx_b, b = events_list[i + 1]
            end_a = a.metadata.get("end", "")
            start_b = b.metadata.get("start", "")
            if end_a and start_b and end_a > start_b:
                items[idx_a].priority = "high"
                items[idx_a].title = f"⚠️ {items[idx_a].title}"
                items[idx_b].priority = "high"
                items[idx_b].title = f"⚠️ {items[idx_b].title}"
