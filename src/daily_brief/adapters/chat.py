from __future__ import annotations

from datetime import datetime, timedelta, timezone

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from daily_brief.adapters.base import BaseAdapter
from daily_brief.models import BriefItem


class ChatAdapter(BaseAdapter):
    service_name = "chat"
    section_title = "💬 Chat"

    def __init__(self, config: dict, credentials: Credentials):
        super().__init__(config, credentials)
        self.cfg = config.get("chat", {})
        self.days_back = self.cfg.get("days_back", 1)
        self.max_results = self.cfg.get("max_results", 20)

    def fetch(self) -> list[BriefItem]:
        try:
            return self._fetch_mentions()
        except Exception:
            return []

    def _fetch_mentions(self) -> list[BriefItem]:
        service = build("chat", "v1", credentials=self.credentials, cache_discovery=False)
        items: list[BriefItem] = []

        cutoff = (datetime.now(timezone.utc) - timedelta(days=self.days_back)).isoformat()

        try:
            spaces_result = service.spaces().list(pageSize=20).execute()
        except Exception:
            service.close()
            return []

        for space in spaces_result.get("spaces", []):
            space_name = space.get("displayName", space.get("name", ""))
            space_id = space["name"]

            try:
                msg_result = service.spaces().messages().list(
                    parent=space_id,
                    pageSize=self.max_results,
                    filter=f"createTime > \"{cutoff}\"",
                ).execute()
            except Exception:
                continue

            for msg in msg_result.get("messages", []):
                text = msg.get("text", "")
                mentions = msg.get("annotations", []) or []
                user_annotations = [
                    a for a in mentions
                    if a.get("type") == "USER_MENTION"
                ]

                if not user_annotations:
                    continue

                sender = msg.get("sender", {}).get("displayName", "alguien")
                ts = msg.get("createTime", "")

                items.append(BriefItem(
                    source="chat",
                    title=text[:80] + ("..." if len(text) > 80 else ""),
                    subtitle=f"#{space_name} — {sender} te mencionó",
                    priority="high",
                    timestamp=ts,
                    link=f"https://mail.google.com/chat/u/0/#chat/{space_id.split('/')[-1]}",
                    metadata={"id": msg["name"]},
                ))

        service.close()
        return items
