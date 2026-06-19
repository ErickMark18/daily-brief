from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml


DEFAULT_CONFIG = Path(__file__).resolve().parent.parent.parent / "config.yaml"


def load_config(path: str | None = None) -> dict[str, Any]:
    config_path = Path(path) if path else DEFAULT_CONFIG
    local_path = config_path.with_name("config.local.yaml")

    config: dict[str, Any] = {}
    if config_path.exists():
        with open(config_path, "r") as f:
            config = yaml.safe_load(f) or {}

    if local_path.exists():
        with open(local_path, "r") as f:
            local = yaml.safe_load(f) or {}
        _deep_merge(config, local)

    config.setdefault("credentials_file", "credentials.json")
    config.setdefault("token_file", "token.pickle")
    config.setdefault("services", {
        "gmail": True, "calendar": True, "tasks": True, "chat": False,
    })
    config.setdefault("output", {"style": "auto", "group_by": "service", "show_empty_sections": False})

    return config


def _deep_merge(base: dict, override: dict) -> None:
    for key, value in override.items():
        if key in base and isinstance(base[key], dict) and isinstance(value, dict):
            _deep_merge(base[key], value)
        else:
            base[key] = value
