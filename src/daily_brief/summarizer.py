from __future__ import annotations

import json
import sys
import urllib.request
from datetime import datetime, timezone

from daily_brief.aggregator import DailySummary
from daily_brief.models import BriefItem

PROMPT_TEMPLATE = """\
Eres un asistente ejecutivo. Tu trabajo es leer los datos del día {today} y 
escribir un resumen de 3-6 líneas en español, directo y útil. NO inventes nada 
que no esté en los datos.

Los datos vienen de las cuentas Google del usuario y están organizados así:
  📬 = Correos (Gmail)  |  📅 = Eventos (Calendar)
  ✅ = Tareas (Tasks)    |  💬 = Mensajes (Chat)

REGLAS:
1. Solo habla de lo que aparece en los datos. Si no hay nada de una categoría, no la menciones.
2. Prioriza lo urgente (HIGH) > medio (MEDIUM) > bajo (LOW).
3. Menciona nombres de personas, horas y fechas clave si aparecen.
4. Agrupa por tema si hay relación (ej. "tienes 3 correos de X sobre Y").
5. Escribe en tono directo, como si le hablaras a tu jefe en 30 segundos.
6. NO uses formato markdown, negritas, bullets ni asteriscos.
7. NO empieces con "Aquí está", "Resumen del día" ni frases introductorias.

Datos:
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
    source_names = {
        "gmail": "📬 Correo", "calendar": "📅 Evento",
        "tasks": "✅ Tarea", "chat": "💬 Chat",
        "note": "📝 Nota",
    }
    lines: list[str] = []
    for item in items:
        src = source_names.get(item.source, item.source)
        priority_text = {"high": "URGENTE", "medium": "Normal", "low": "Baja"}.get(item.priority, item.priority)
        line = f"[{priority_text}] {src}: {item.title}"
        if item.subtitle:
            subtitle_clean = item.subtitle.replace("\n", " ").strip()
            line += f" — {subtitle_clean}"
        lines.append(line)
    return "\n".join(lines)


def _call_ollama(items_text: str, cfg: dict) -> str:
    model = cfg.get("model", "mistral")
    base_url = cfg.get("base_url", "http://localhost:11434")

    today = datetime.now().strftime("%d/%m/%Y")
    prompt = PROMPT_TEMPLATE.format(today=today, items_text=items_text)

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

    today = datetime.now().strftime("%d/%m/%Y")
    prompt = PROMPT_TEMPLATE.format(today=today, items_text=items_text)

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
