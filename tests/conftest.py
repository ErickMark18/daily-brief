from datetime import datetime, timezone, timedelta

import pytest

from daily_brief.models import BriefItem


@pytest.fixture
def today_iso():
    return datetime.now(timezone.utc).isoformat()


@pytest.fixture
def yesterday_iso():
    return (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()


@pytest.fixture
def sample_items(today_iso, yesterday_iso):
    return {
        "gmail": [
            BriefItem(source="gmail", title="Urgente de jefa", subtitle="jefa@",
                      priority="high", timestamp=yesterday_iso, metadata={"id": "g1"}),
            BriefItem(source="gmail", title="Newsletter", subtitle="news@",
                      priority="low", timestamp=today_iso, metadata={"id": "g2"}),
        ],
        "calendar": [
            BriefItem(source="calendar", title="Reunión 10:00", subtitle="10:00 - 10:30",
                      priority="medium", timestamp=today_iso, metadata={"id": "c1"}),
        ],
        "tasks": [
            BriefItem(source="tasks", title="Tarea vencida", subtitle="[Dev]",
                      priority="high", timestamp=yesterday_iso[:10], metadata={"id": "t1"}),
            BriefItem(source="tasks", title="Tarea hoy", subtitle="[Dev]",
                      priority="medium", timestamp=today_iso[:10], metadata={"id": "t2"}),
        ],
    }


@pytest.fixture
def empty_items():
    return {"gmail": [], "calendar": [], "tasks": []}
