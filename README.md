# Daily Brief

CLI que consolida Gmail, Calendar, Tasks y Chat en un solo briefing diario desde tu terminal.
Incluye resumen LLM (Ollama/OpenAI), notificaciones macOS, modo standup, exportación Markdown y perfiles.

```
╭──────────────────────────────────────────────────────────────────╮
│ Daily Brief — Friday 19 de June                                  │
│ ⚡ 4 urgente(s)                                                   │
│                                                                  │
│ Correo urgente de jefa pidiendo presupuesto Q3. Tienes demo a    │
│ las 16:00 y 1:1 a las 10:00. El endpoint de auth sigue vencido.  │
╰──────────────────────────────────────────────────────────────────╯

📬 Correo — Ayer
 ●  Presupuesto Q3
      jefa@empresa.com

📬 Correo — Hoy
 ●  Bug en producción — ¿ETA?
      cliente@externo.com

📅 Calendario — Hoy
 ●  1:1 con equipo        10:00 - 10:30
 ●  ⚠️ Demo cliente        16:00 - 17:00

✅ Tareas — Ayer
 ●  Terminar endpoint auth
      [Dev] 🔴 VENCIDA

✅ Tareas — Hoy
 ●  Revisar PR #342
      [Dev] 📌 Hoy

━ 7 items  ·  📬 3, 📅 2, ✅ 2
```

## Instalación

```bash
git clone <repo-url> daily-brief
cd daily-brief
./install.sh
```

El script detecta automáticamente tu Python (>= 3.9), crea el venv, instala dependencias y te ofrece añadir el alias `brief`.

## Configuración

### 1. Google Cloud Console

1. Ve a [Google Cloud Console](https://console.cloud.google.com/apis/dashboard)
2. Crea un proyecto → **Biblioteca** → habilita **Gmail API**, **Calendar API**, **Tasks API** (+ Chat API opcional)
3. **Credenciales** → **Crear OAuth 2.0 Client ID** → tipo "Aplicación de escritorio"
4. Descarga el JSON, renómbralo a `credentials.json` y ponlo en la raíz del proyecto

### 2. Wizard

```bash
daily-brief setup
```

Te guía por: verificar credenciales, elegir servicios, VIPs, horario laboral, autenticación OAuth, y opcionalmente arranque automático diario en macOS.

### 3. Primer briefing

```bash
brief
```

O si no añadiste el alias:

```bash
daily-brief brief
```

La segunda ejecución solo muestra novedades (los ya vistos se cachean en `brief_cache.db`).

## Uso

```bash
# Formatos de salida
daily-brief brief                          # texto enriquecido (auto)
daily-brief brief -o json                  # JSON para scripts
daily-brief brief -o standup               # Ayer / Hoy / Bloqueos
daily-brief brief -o md                    # Markdown para Obsidian/Notion

# Filtrar servicios
daily-brief brief --no-chat
daily-brief brief --no-gmail --no-tasks

# Perfiles
daily-brief -p weekend brief               # usa config.weekend.yaml
daily-brief -p work brief                  # usa config.work.yaml
```

## Formatos de salida

### `auto` (por defecto)
Salida enriquecida con Rich: panel cyan, colores por prioridad (🔴 alta, 🟡 media, ⚪ baja), secciones por servicio con subgrupos Ayer/Hoy.

### `standup`
```
📋 Ayer
  📬 Correo de jefa — necesito presupuesto Q3

🎯 Hoy
  📬 Bug en producción — ¿ETA?
  📅 1:1 equipo — 10:00

⚠️  Bloqueos
  📬 Bug en producción — cliente@externo.com
  ✅ Endpoint auth — VENCIDA
```

### `md` (Markdown)
Exporta un documento markdown con emojis de prioridad, enlaces y metadatos. Ideal para guardar como nota diaria.

### `json`
Objeto JSON con todas las secciones, útil para scripts y automatización.

### `minimal`
Solo muestra los items urgentes. Actívalo con `output.style: "minimal"` en la config.

### `plain`
Texto sin formato Rich, apto para logs y tuberías. Actívalo con `output.style: "plain"`.

## Resumen LLM

Genera una síntesis en lenguaje natural de todos tus items usando un LLM local (Ollama) o en la nube (OpenAI).

### Con Ollama (local, gratuito)

```bash
brew install ollama
ollama pull gemma2:2b
```

Añade a `config.local.yaml`:

```yaml
llm:
  provider: "ollama"
  model: "gemma2:2b"
```

Modelos recomendados por consumo de RAM:

| Modelo | RAM | Calidad |
|--------|-----|---------|
| `gemma2:2b` | ~1.5 GB | Buena |
| `phi3:mini` | ~2.5 GB | Muy buena |
| `llama3.2` | ~2 GB | Buena |
| `mistral` | ~4 GB | Excelente |

### Con OpenAI

```yaml
llm:
  provider: "openai"
  model: "gpt-4o-mini"
  api_key: "sk-..."
```

El resumen aparece en cursiva dentro del panel de cabecera.

## Notificaciones macOS

Actívalo en `config.local.yaml`:

```yaml
output:
  notify: true
```

Cuando hay items urgentes, salta una notificación nativa del sistema.

## Perfiles

Crea configuraciones distintas para distintos contextos. Ejemplo `config.weekend.yaml`:

```yaml
services:
  gmail: true
  calendar: false
  tasks: false
  chat: false

output:
  style: "minimal"
  day_split: false
```

Úsalo con:

```bash
daily-brief -p weekend brief
```

Cada perfil usa su propia caché (`brief_cache.weekend.db`) y su propio archivo local (`config.weekend.local.yaml`).

## Personalización

Edita `config.local.yaml`:

```yaml
services:
  gmail: true
  calendar: true
  tasks: true
  chat: false

gmail:
  vip_senders: ["jefa@empresa.com", "clave@cliente.com"]
  skip_labels:
    - CATEGORY_PROMOTIONS
    - CATEGORY_SOCIAL
  skip_patterns: ["newsletter", "unsubscribe", "oferta"]
  days_back: 2
  max_results: 20

calendar:
  working_hours_start: "09:00"
  working_hours_end: "18:00"
  look_ahead_days_end: 7
  highlight_conflicts: true

tasks:
  max_results: 20
  include_overdue: true

output:
  style: "auto"        # auto | plain | minimal
  group_by: "service"  # service | priority
  day_split: true      # separar Ayer / Hoy
  show_empty_sections: false
  notify: false        # notificaciones macOS

cache:
  max_age_days: 7
```

## Arranque automático (macOS)

Si aceptaste durante el wizard, se instala en `~/Library/LaunchAgents/com.dailybrief.brief.plist` y se ejecuta cada día a las 8:00 AM. Logs en `logs/`.

```bash
launchctl load ~/Library/LaunchAgents/com.dailybrief.brief.plist   # activar
launchctl unload ~/Library/LaunchAgents/com.dailybrief.brief.plist # desactivar
```

## Tests

```bash
pytest tests/ -v    # 30 tests
```

Cubre: agregador (día, prioridad, secciones), caché SQLite, carga/config/merge YAML, todos los formatos de salida, y constructor de prompts del LLM.

## Estructura

```
daily-brief/
├── install.sh               # Instalación automática
├── config.yaml              # Config por defecto
├── config.weekend.yaml      # Perfil de ejemplo
├── config.local.yaml        # Tu config personal (gitignored)
├── credentials.json         # OAuth Google Cloud (gitignored)
├── tests/                   # Tests con pytest
│   ├── conftest.py
│   ├── test_aggregator.py
│   ├── test_cache.py
│   ├── test_config.py
│   ├── test_formatter.py
│   └── test_summarizer.py
└── src/daily_brief/
    ├── main.py              # CLI (click)
    ├── google_auth.py       # OAuth2 unificado
    ├── config.py            # Carga + merge YAML + perfiles
    ├── cache.py             # SQLite cache + rotación
    ├── aggregator.py        # Agrupación Ayer/Hoy + prioridades
    ├── formatter.py         # Render Rich + Markdown + Standup
    ├── notifier.py          # Notificaciones nativas macOS
    ├── summarizer.py        # Resumen LLM (Ollama + OpenAI)
    ├── setup_wizard.py      # Wizard interactivo
    ├── models.py            # BriefItem dataclass
    └── adapters/
        ├── base.py
        ├── gmail.py
        ├── calendar.py
        ├── tasks.py
        └── chat.py
```
