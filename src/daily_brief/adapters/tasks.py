from __future__ import annotations

from datetime import date, datetime

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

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

    def fetch(self) -> list[BriefItem]:
        service = build("tasks", "v1", credentials=self.credentials, cache_discovery=False)

        tasklists = service.tasklists().list(maxResults=10).execute()
        items: list[BriefItem] = []
        today = date.today().isoformat()

        for tl in tasklists.get("items", []):
            tasks = service.tasks().list(
                tasklist=tl["id"],
                showCompleted=False,
                showHidden=True,
                maxResults=self.max_results,
                dueMax=today + "T23:59:59Z",
            ).execute()

            for task in tasks.get("items", []):
                due = task.get("due")
                if not due:
                    continue

                due_date = due[:10]
                if due_date > today:
                    continue
                if due_date < today and not self.include_overdue:
                    continue

                due_label = "🔴 VENCIDA" if due_date < today else "📌 Hoy"
                priority = "high" if due_date < today else "medium"
                notes = task.get("notes", "")
                note_preview = f" — {notes[:60]}..." if notes else ""

                items.append(BriefItem(
                    source="tasks",
                    title=task.get("title", "(sin título)"),
                    subtitle=f"[{tl.get('title', 'Mis tareas')}] {due_label}{note_preview}",
                    priority=priority,
                    timestamp=due,
                    link=task.get("webViewLink", ""),
                    metadata={"id": task["id"]},
                ))

        service.close()
        return sorted(items, key=lambda i: (0 if i.priority == "high" else 1, i.timestamp))
