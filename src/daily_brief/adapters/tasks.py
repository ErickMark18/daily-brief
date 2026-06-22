from __future__ import annotations

from datetime import datetime, timedelta, timezone

from google.oauth2.credentials import Credentials

from daily_brief.adapters.base import BaseAdapter
from daily_brief.models import BriefItem


class TasksAdapter(BaseAdapter):
    service_name = "tasks"
    section_title = "✅ Tareas"

    def __init__(self, config: dict, credentials: Credentials):
        super().__init__(config, credentials)
        self.cfg = config.get("tasks", {})
        self.max_results = self.cfg.get("max_results", 20)
        self.include_overdue = self.cfg.get("include_overdue", True)
        self.look_ahead_days = self.cfg.get("look_ahead_days", 30)
        self.skip_tasklists = set(self.cfg.get("skip_tasklists", []))

    def fetch(self) -> list[BriefItem]:
        with self._service("tasks", "v1") as service:
            tasklists = service.tasklists().list(maxResults=10).execute()
            items: list[BriefItem] = []
            today = datetime.now(timezone.utc).date()
            today_str = today.isoformat()
            cutoff = (today + timedelta(days=self.look_ahead_days)).isoformat()

            for tl in tasklists.get("items", []):
                tl_title = tl.get("title", "Mis tareas")
                if tl_title in self.skip_tasklists:
                    continue

                tasks = service.tasks().list(
                    tasklist=tl["id"],
                    showCompleted=False,
                    showHidden=True,
                    maxResults=self.max_results,
                ).execute()

                for task in tasks.get("items", []):
                    due = task.get("due")
                    notes = task.get("notes", "")
                    note_preview = f" — {notes[:60]}..." if notes else ""

                    if not due:
                        items.append(BriefItem(
                            source="tasks",
                            title=task.get("title", "(sin título)"),
                            subtitle=f"[{tl_title}] 📌 Hoy{note_preview}",
                            priority="medium",
                            timestamp=today_str,
                            link=task.get("webViewLink", ""),
                            metadata={"id": task["id"]},
                        ))
                        continue

                    due_date = due[:10]
                    if due_date < today_str and not self.include_overdue:
                        continue
                    if due_date > cutoff:
                        continue

                    if due_date < today_str:
                        due_label = "🔴 VENCIDA"
                        priority = "high"
                    elif due_date == today_str:
                        due_label = "📌 Hoy"
                        priority = "medium"
                    else:
                        parts = due_date.split("-")
                        due_label = f"📅 {parts[2]}/{parts[1]}"
                        priority = "low"

                    items.append(BriefItem(
                        source="tasks",
                        title=task.get("title", "(sin título)"),
                        subtitle=f"[{tl_title}] {due_label}{note_preview}",
                        priority=priority,
                        timestamp=due,
                        link=task.get("webViewLink", ""),
                        metadata={"id": task["id"]},
                    ))

        return sorted(items, key=lambda i: (0 if i.priority == "high" else 1, i.timestamp))
