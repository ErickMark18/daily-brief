from datetime import date, datetime, timedelta, timezone

from daily_brief.aggregator import aggregate, day_label


class TestDayLabel:
    def test_today(self, today_iso):
        assert day_label(today_iso) == "Hoy"

    def test_yesterday(self, yesterday_iso):
        assert day_label(yesterday_iso) == "Ayer"

    def test_older_date(self):
        assert day_label("2020-01-01") != "Hoy"
        assert day_label("2020-01-01") != "Ayer"

    def test_empty_timestamp(self):
        assert day_label("") == ""

    def test_email_date_format(self):
        dt = datetime(2026, 6, 18, 14, 22, 0, tzinfo=timezone.utc)
        today = date.today()
        if dt.astimezone().date() == today:
            expected = "Hoy"
        elif dt.astimezone().date() == today - timedelta(days=1):
            expected = "Ayer"
        else:
            expected = "18/06"
        assert day_label("Thu, 18 Jun 2026 14:22:00 +0000") == expected


class TestAggregate:
    def test_service_grouping(self, sample_items):
        s = aggregate(sample_items, day_split=False)
        assert s.total == 5
        assert s.urgent == 2
        assert "📬 Correo" in s.sections

    def test_priority_grouping(self, sample_items):
        s = aggregate(sample_items, group_by="priority")
        assert "high" in s.sections
        assert "medium" in s.sections
        assert "low" in s.sections
        assert len(s.sections["high"]) == 2

    def test_day_split(self, sample_items):
        s = aggregate(sample_items, day_split=True)
        assert any("Ayer" in k for k in s.sections.keys())
        assert any("Hoy" in k for k in s.sections.keys())

    def test_empty(self, empty_items):
        s = aggregate(empty_items)
        assert s.total == 0
        assert s.urgent == 0

    def test_show_empty_sections(self, empty_items):
        s = aggregate(empty_items, show_empty=True, day_split=False)
        assert len(s.sections) > 0

    def test_slice_title(self, sample_items):
        s = aggregate(sample_items, day_split=False)
        assert "📬 2" in s.slice_title or "📬" in s.slice_title
