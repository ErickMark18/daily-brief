# Daily Brief

CLI que consolida Gmail, Calendar, Tasks y Chat en un solo briefing diario desde tu terminal.

```
╭─────────────────────────────────╮
│ Daily Brief — Friday 19 de June │
│ ⚡ 4 urgente(s)                 │
╰─────────────────────────────────╯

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
git clone <repo-url>
cd daily-brief
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Configuración paso a paso

### 1. Crear proyecto en Google Cloud

1. Ve a [Google Cloud Console](https://console.cloud.google.com/apis/dashboard)
2. Crea un proyecto o selecciona uno existente
3. En **Biblioteca**, habilita las APIs:
   - **Gmail API**
   - **Google Calendar API**
   - **Google Tasks API**
   - **Google Chat API** (opcional, solo para cuentas Workspace)
4. Ve a **Credenciales** → **Crear credenciales** → **OAuth 2.0 Client ID**
5. Tipo de aplicación: **Aplicación de escritorio**
6. Descarga el JSON y renómbralo a `credentials.json`
7. Colócalo en la raíz del proyecto (`daily-brief/credentials.json`)

### 2. Ejecutar el wizard

```bash
daily-brief setup
```

El wizard te guiará por:
- Verificar `credentials.json`
- Seleccionar servicios (Gmail, Calendar, Tasks, Chat)
- Configurar remitentes VIP
- Horario laboral
- Autenticarte por primera vez (abre el navegador)
- Opcional: instalar arranque automático diario a las 8 AM en macOS

### 3. Primer briefing

```bash
daily-brief brief
```

La segunda ejecución solo mostrará items nuevos (los ya vistos se almacenan en `brief_cache.db`).

## Personalización

Copia `config.yaml` a `config.local.yaml` y edita:

```yaml
gmail:
  vip_senders: ["jefa@empresa.com", "cliente@clave.com"]  # prioridad alta
  skip_patterns: ["newsletter", "unsubscribe", "oferta"]   # ignorar

calendar:
  working_hours_start: "09:00"
  working_hours_end: "18:00"

output:
  style: "auto"        # auto | plain | minimal
  group_by: "service"  # service | priority
  day_split: true      # separar Ayer / Hoy
```

## Uso

```bash
# Briefing completo
daily-brief brief

# Solo correo y calendario, sin caché visual
daily-brief brief --no-tasks --no-chat

# Salida JSON para scripts
daily-brief brief -o json | jq .

# Estilo mínimo — solo urgentes
# (configurar output.style: "minimal" en config.yaml)

# Solo tareas pendientes
daily-brief brief --no-gmail --no-calendar --no-chat
```

## Arranque automático (macOS)

Si aceptaste durante el wizard, el plist se instaló en:
```
~/Library/LaunchAgents/com.dailybrief.brief.plist
```

Ejecuta el briefing cada día a las 8:00 AM. Para cargarlo:

```bash
launchctl load ~/Library/LaunchAgents/com.dailybrief.brief.plist
```

Los logs van a `daily-brief/logs/`.

## Estructura

```
daily-brief/
├── config.yaml              # Configuración por defecto
├── config.local.yaml        # Tu configuración personal (gitignored)
├── credentials.json         # OAuth 2.0 de Google Cloud (gitignored)
├── token.pickle             # Token guardado tras primera auth (gitignored)
├── brief_cache.db           # SQLite — IDs ya vistos (gitignored)
└── src/daily_brief/
    ├── main.py              # CLI entrypoint (click)
    ├── google_auth.py       # OAuth2 unificado
    ├── config.py            # Carga y merge de YAML
    ├── cache.py             # SQLite cache + rotación
    ├── aggregator.py        # Agrupación Ayer/Hoy + prioridades
    ├── formatter.py         # Render con Rich
    ├── setup_wizard.py      # Wizard interactivo
    ├── models.py            # BriefItem dataclass
    └── adapters/
        ├── base.py          # ABC
        ├── gmail.py         # Gmail API
        ├── calendar.py      # Calendar API
        ├── tasks.py         # Tasks API
        └── chat.py          # Chat API
```
