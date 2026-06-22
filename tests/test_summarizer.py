from daily_brief.models import BriefItem
from daily_brief.summarizer import _build_items_text


class TestSummarizer:
    def test_build_items_text(self, sample_items):
        all_items = []
        for items in sample_items.values():
            all_items.extend(items)
        text = _build_items_text(all_items)
        assert "Urgente de jefa" in text
        assert "NEWSLETTER" in text or "Newsletter" in text
        assert "Reunión" in text

    def test_build_items_text_empty(self):
        assert _build_items_text([]) == ""

    def test_build_items_text_includes_priorities(self):
        items = [BriefItem(source="gmail", title="Test", priority="high")]
        text = _build_items_text(items)
        assert "URGENTE" in text
