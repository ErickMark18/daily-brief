from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class BriefItem:
    source: str
    title: str
    subtitle: str = ""
    priority: str = "low"          # high | medium | low
    timestamp: str = ""
    link: str = ""
    metadata: dict = field(default_factory=dict)
