from __future__ import annotations

import json
import sys
import urllib.request
from datetime import datetime, timezone

from daily_brief.aggregator import DailySummary
from daily_brief.models import BriefItem

PROMPT_TEMPLATE = """\
Eres un asistente que genera un resumen diario ejecutivo. Resume en 3-6 líneas, 
en español directo, cubriendo solo lo que haya:

- Correos que requieren acción urgente
- Eventos clave de la agenda
- Tareas vencidas o para hoy
- Menciones en chat que necesitan respuesta

No menciones secciones vacías. Sé concreto con nombres y horas.
NO uses formato markdown, solo texto plano.
NO empieces con frases como "Aquí está el resumen" o "Resumen del día".

Datos del día:
{items_text}

Resumen:"""


def summarize(summary: DailySummary, config: dict) -> str | None:
    llm_cfg = config.get("llm", {})
    provider = llm_cfg.get("provider", "ollama")

    all_items = _flatten(summary)
    if not all_items:
        return None

    items_text = _build_items_text(all_items)

    if provider == "ollama":
        return _call_ollama(items_text, llm_cfg)
    elif provider == "openai":
        return _call_openai(items_text, llm_cfg)
    else:
        return f"[LLM no configurado — {provider}]"


def _flatten(summary: DailySummary) -> list[BriefItem]:
    all_items: list[BriefItem] = []
    for items in summary.items.values():
        all_items.extend(items)
    return all_items


def _build_items_text(items: list[BriefItem]) -> str:
    lines: list[str] = []
    for item in items:
        source_icon = {
            "gmail": "📬", "calendar": "📅",
            "tasks": "✅", "chat": "💬",
        }.get(item.source, "•")
        lines.append(f"{source_icon} [{item.priority.upper()}] {item.title}")
        if item.subtitle:
            lines.append(f"   {item.subtitle}")
    return "\n".join(lines)


def _call_ollama(items_text: str, cfg: dict) -> str:
    model = cfg.get("model", "mistral")
    base_url = cfg.get("base_url", "http://localhost:11434")

    prompt = PROMPT_TEMPLATE.format(items_text=items_text)

    data = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{base_url}/api/chat",
        data=data,
        headers={"Content-Type": "application/json"},
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read())
            return result.get("message", {}).get("content", "").strip()
    except Exception as exc:
        return f"[Ollama no disponible ({exc}) — instálalo con: brew install ollama]"


def _call_openai(items_text: str, cfg: dict) -> str:
    model = cfg.get("model", "gpt-4o-mini")
    api_key = cfg.get("api_key", "")
    base_url = cfg.get("base_url", "https://api.openai.com/v1")

    if not api_key:
        return "[OpenAI: falta api_key en config]"

    prompt = PROMPT_TEMPLATE.format(items_text=items_text)

    data = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 300,
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read())
            return result.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
    except Exception as exc:
        return f"[OpenAI error: {exc}]"
