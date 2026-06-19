from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from daily_brief.models import BriefItem


class Cache:
    _create_sql = """
    CREATE TABLE IF NOT EXISTS seen (
        id       TEXT PRIMARY KEY,
        source   TEXT NOT NULL,
        seen_at  TEXT NOT NULL DEFAULT (datetime('now'))
    );
    CREATE INDEX IF NOT EXISTS idx_seen_source ON seen(source);
    CREATE INDEX IF NOT EXISTS idx_seen_at     ON seen(seen_at);
    """

    def __init__(self, db_path: str = "brief_cache.db", max_age_days: int = 7):
        self.db_path = Path(db_path)
        self.max_age_days = max_age_days
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(str(self.db_path)) as conn:
            conn.executescript(self._create_sql)

    def is_new(self, item: BriefItem) -> bool:
        raw_id = item.metadata.get("id")
        if not raw_id:
            return True
        with sqlite3.connect(str(self.db_path)) as conn:
            cur = conn.execute("SELECT 1 FROM seen WHERE id = ?", (raw_id,))
            return cur.fetchone() is None

    def mark_seen(self, items: list[BriefItem]) -> None:
        with sqlite3.connect(str(self.db_path)) as conn:
            conn.executemany(
                "INSERT OR IGNORE INTO seen (id, source) VALUES (?, ?)",
                [(i.metadata["id"], i.source) for i in items if i.metadata.get("id")],
            )

    def prune(self) -> int:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=self.max_age_days)).isoformat()
        with sqlite3.connect(str(self.db_path)) as conn:
            cur = conn.execute("DELETE FROM seen WHERE seen_at < ?", (cutoff,))
            return cur.rowcount

    def filter_new(self, items: list[BriefItem]) -> list[BriefItem]:
        result: list[BriefItem] = []
        new_items: list[BriefItem] = []
        with sqlite3.connect(str(self.db_path)) as conn:
            for item in items:
                raw_id = item.metadata.get("id")
                if not raw_id:
                    result.append(item)
                    continue
                cur = conn.execute("SELECT 1 FROM seen WHERE id = ?", (raw_id,))
                if cur.fetchone() is None:
                    result.append(item)
                    new_items.append(item)
        self.mark_seen(new_items)
        return result
