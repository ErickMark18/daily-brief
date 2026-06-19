from __future__ import annotations

import subprocess
import sys

from daily_brief.aggregator import DailySummary


def notify(summary: DailySummary) -> None:
    """Send native macOS notification if there are urgent items."""
    if sys.platform != "darwin":
        return

    urgent = [i for items in summary.items.values() for i in items if i.priority == "high"]
    if not urgent:
        return

    count = len(urgent)
    preview = "\n".join(
        f"• {item.title}" for item in urgent[:5]
    )
    if count > 5:
        preview += f"\n  ... y {count - 5} más"

    script = (
        f'display notification "{preview}" '
        f'with title "⚡ Daily Brief — {count} urgente(s)" '
        f'sound name "Glass"'
    )
    try:
        subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            timeout=5,
        )
    except Exception:
        pass
