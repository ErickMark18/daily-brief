from __future__ import annotations

from abc import ABC, abstractmethod
from contextlib import contextmanager

from google.oauth2.credentials import Credentials

from daily_brief.models import BriefItem


class BaseAdapter(ABC):
    def __init__(self, config: dict, credentials: Credentials):
        self.config = config
        self.credentials = credentials

    @abstractmethod
    def fetch(self) -> list[BriefItem]:
        ...

    @property
    @abstractmethod
    def section_title(self) -> str:
        ...

    @property
    @abstractmethod
    def service_name(self) -> str:
        ...

    @contextmanager
    def _service(self, api_name: str, version: str):
        from googleapiclient.discovery import build
        service = build(api_name, version, credentials=self.credentials, cache_discovery=False)
        try:
            yield service
        finally:
            service.close()
