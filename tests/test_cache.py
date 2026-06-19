import tempfile
import os

from daily_brief.models import BriefItem
from daily_brief.cache import Cache


class TestCache:
    def test_filter_new_returns_all_on_first_run(self):
        db = os.path.join(tempfile.mkdtemp(), "test.db")
        c = Cache(db_path=db)
        items = [
            BriefItem(source="gmail", title="Test", metadata={"id": "m1"}),
            BriefItem(source="gmail", title="Test2", metadata={"id": "m2"}),
        ]
        result = c.filter_new(items)
        assert len(result) == 2
        os.unlink(db)

    def test_filter_new_skips_seen(self):
        db = os.path.join(tempfile.mkdtemp(), "test.db")
        c = Cache(db_path=db)
        items = [BriefItem(source="gmail", title="Test", metadata={"id": "m1"})]
        c.filter_new(items)
        result = c.filter_new(items)
        assert len(result) == 0
        os.unlink(db)

    def test_is_new(self):
        db = os.path.join(tempfile.mkdtemp(), "test.db")
        c = Cache(db_path=db)
        item = BriefItem(source="gmail", title="Test", metadata={"id": "m1"})
        assert c.is_new(item) is True
        c.mark_seen([item])
        assert c.is_new(item) is False
        os.unlink(db)

    def test_item_without_id_always_new(self):
        db = os.path.join(tempfile.mkdtemp(), "test.db")
        c = Cache(db_path=db)
        item = BriefItem(source="gmail", title="Test")
        assert c.is_new(item) is True
        result = c.filter_new([item])
        assert len(result) == 1
        os.unlink(db)

    def test_prune_removes_old_entries(self):
        db = os.path.join(tempfile.mkdtemp(), "test.db")
        c = Cache(db_path=db, max_age_days=0)
        items = [BriefItem(source="gmail", title="Test", metadata={"id": "m1"})]
        c.filter_new(items)
        removed = c.prune()
        assert removed >= 1
        os.unlink(db)

    def test_mark_seen_ignores_duplicates(self):
        db = os.path.join(tempfile.mkdtemp(), "test.db")
        c = Cache(db_path=db)
        item = BriefItem(source="gmail", title="Test", metadata={"id": "m1"})
        c.mark_seen([item])
        c.mark_seen([item])  # should not raise
        os.unlink(db)
