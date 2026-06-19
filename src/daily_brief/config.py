from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml


DEFAULT_CONFIG = Path(__file__).resolve().parent.parent.parent / "config.yaml"


def load_config(path: str | None = None, profile: str | None = None) -> dict[str, Any]:
    if path:
        config_path = Path(path)
    elif profile:
        project_root = Path(__file__).resolve().parent.parent.parent
        candidate = project_root / f"config.{profile}.yaml"
        config_path = candidate if candidate.exists() else DEFAULT_CONFIG
    else:
        config_path = DEFAULT_CONFIG

    config: dict[str, Any] = {}
    if config_path.exists():
        with open(config_path, "r") as f:
            config = yaml.safe_load(f) or {}

    local_suffix = f".{profile}.local.yaml" if profile else ".local.yaml"
    local_path = config_path.with_name(config_path.name.replace(".yaml", local_suffix))
    if not local_path.exists():
        local_path = config_path.with_name("config.local.yaml")

    if local_path.exists():
        with open(local_path, "r") as f:
            local = yaml.safe_load(f) or {}
        _deep_merge(config, local)

    config.setdefault("credentials_file", "credentials.json")
    config.setdefault("token_file", "token.pickle")
    config.setdefault("cache", {})
    config["cache"].setdefault("db_file", "brief_cache.db")
    config.setdefault("services", {
        "gmail": True, "calendar": True, "tasks": True, "chat": False,
    })
    config.setdefault("output", {"style": "auto", "group_by": "service", "show_empty_sections": False})

    config["_config_dir"] = str(config_path.parent.resolve())

    return config


def _deep_merge(base: dict, override: dict) -> None:
    for key, value in override.items():
        if key in base and isinstance(base[key], dict) and isinstance(value, dict):
            _deep_merge(base[key], value)
        else:
            base[key] = value
