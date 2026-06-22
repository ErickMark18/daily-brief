from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from google.oauth2.credentials import Credentials

from daily_brief.adapters.base import BaseAdapter
from daily_brief.models import BriefItem


class GmailAdapter(BaseAdapter):
    service_name = "gmail"
    section_title = "📬 Correo"

    def __init__(self, config: dict, credentials: Credentials):
        super().__init__(config, credentials)
        self.gmail_config = config.get("gmail", {})
        self.vip = set(self.gmail_config.get("vip_senders", []))
        self.skip_labels = self.gmail_config.get("skip_labels", [])
        self.skip_patterns = [
            re.compile(p, re.IGNORECASE)
            for p in self.gmail_config.get("skip_patterns", [])
        ]
        self.days_back = self.gmail_config.get("days_back", 2)
        self.max_results = self.gmail_config.get("max_results", 20)

    def fetch(self) -> list[BriefItem]:
        with self._service("gmail", "v1") as service:
            date_filter = (datetime.now(timezone.utc) - timedelta(days=self.days_back)).strftime("%Y/%m/%d")
            query = f"is:unread after:{date_filter}"
            for label in self.skip_labels:
                query += f" -label:{label}"

            results = service.users().messages().list(
                userId="me", q=query, maxResults=self.max_results,
            ).execute()

            messages = results.get("messages", [])
            items: list[BriefItem] = []

            for msg in messages:
                detail = service.users().messages().get(
                    userId="me", id=msg["id"], format="metadata",
                    metadataHeaders=["From", "Subject", "Date"],
                ).execute()

                headers = {
                    h["name"].lower(): h["value"]
                    for h in detail.get("payload", {}).get("headers", [])
                }
                subject = headers.get("subject", "(sin asunto)")
                sender = headers.get("from", "desconocido")
                date_str = headers.get("date", "")

                if self._should_skip(subject, sender):
                    continue

                sender_email = self._extract_email(sender)
                priority = "high" if sender_email in self.vip else "medium"

                items.append(BriefItem(
                    source="gmail",
                    title=subject,
                    subtitle=sender,
                    priority=priority,
                    timestamp=date_str,
                    link=f"https://mail.google.com/mail/u/0/#inbox/{msg['id']}",
                    metadata={"id": msg["id"]},
                ))

        return items

    def _should_skip(self, subject: str, sender: str) -> bool:
        combined = f"{subject} {sender}"
        return any(p.search(combined) for p in self.skip_patterns)

    @staticmethod
    def _extract_email(from_header: str) -> str:
        match = re.search(r"<([^>]+)>", from_header)
        if match:
            return match.group(1).lower()
        return from_header.strip().lower()
