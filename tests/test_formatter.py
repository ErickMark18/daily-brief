import io
import sys

from daily_brief.aggregator import aggregate
from daily_brief.formatter import render


def _captured_render(items, style="auto", llm_summary=None):
    s = aggregate(items, day_split=False)
    buf = io.StringIO()
    from rich.console import Console
    cons = Console(file=buf, force_terminal=False)
    # Temporarily replace the console in render
    from daily_brief import formatter
    original_console = formatter.Console
    formatter.Console = lambda **kw: cons
    try:
        render(s, style=style, llm_summary=llm_summary)
    finally:
        formatter.Console = original_console
    return buf.getvalue()


class TestFormatter:
    def test_auto_style(self, sample_items):
        output = _captured_render(sample_items, style="auto")
        assert "Daily Brief" in output
        assert "Correo" in output

    def test_plain_style(self, sample_items):
        output = _captured_render(sample_items, style="plain")
        assert "Daily Brief" in output

    def test_minimal_style(self, sample_items):
        output = _captured_render(sample_items, style="minimal")
        assert "urgente" in output.lower()

    def test_standup_style(self, sample_items):
        output = _captured_render(sample_items, style="standup")
        assert "Standup" in output
        assert "Ayer" in output

    def test_empty(self, empty_items):
        output = _captured_render(empty_items, style="auto")
        assert "Todo al día" in output or "Nada pendiente" in output

    def test_with_llm_summary(self, sample_items):
        output = _captured_render(sample_items, llm_summary="Resumen de prueba")
        assert "Resumen de prueba" in output
