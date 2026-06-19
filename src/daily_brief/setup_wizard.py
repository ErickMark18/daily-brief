from __future__ import annotations

import os
import sys
import webbrowser
from pathlib import Path

import click
import yaml

CONFIG_TEMPLATE = """\
services:
  gmail: true
  calendar: true
  tasks: true
  chat: false

gmail:
  days_back: 2
  max_results: 20
  vip_senders: []
  skip_labels:
    - CATEGORY_PROMOTIONS
    - CATEGORY_SOCIAL
  skip_patterns:
    - "newsletter"
    - "unsubscribe"

calendar:
  look_ahead_days_start: 0
  look_ahead_days_end: 7
  highlight_conflicts: true
  working_hours_start: "09:00"
  working_hours_end: "18:00"

tasks:
  max_results: 20
  include_overdue: true

chat:
  days_back: 1
  max_results: 20

output:
  style: "auto"
  group_by: "service"
  show_empty_sections: false
  day_split: true

cache:
  db_file: "brief_cache.db"
  max_age_days: 7
"""

LAUNCHD_TEMPLATE = """\
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
 "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.dailybrief.brief</string>
    <key>ProgramArguments</key>
    <array>
        <string>/bin/bash</string>
        <string>{wrapper_script}</string>
    </array>
    <key>RunAtLoad</key>
    <false/>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key>
        <integer>8</integer>
        <key>Minute</key>
        <integer>0</integer>
    </dict>
    <key>StandardOutPath</key>
    <string>{log_dir}/daily-brief.out.log</string>
    <key>StandardErrorPath</key>
    <string>{log_dir}/daily-brief.err.log</string>
</dict>
</plist>
"""

WRAPPER_TEMPLATE = """\
#!/bin/bash
export PATH="{venv_bin}:$PATH"
exec {venv_bin}/daily-brief --config "{config_path}" brief
"""


def run(project_dir: Path) -> None:
    click.echo()
    click.echo(click.style("⚙️  Daily Brief — Setup Wizard", bold=True, fg="cyan"))
    click.echo("=" * 50)

    _step_google_cloud(project_dir)
    _step_credentials(project_dir)
    _step_config(project_dir)
    _step_authenticate(project_dir)
    _step_autostart(project_dir)


def _step_google_cloud(project_dir: Path) -> None:
    click.echo()
    click.echo(click.style("Paso 1/6: Google Cloud Console", bold=True))
    click.echo()
    click.echo("Necesitas un proyecto en Google Cloud con las APIs habilitadas:")
    click.echo("  • Gmail API")
    click.echo("  • Google Calendar API")
    click.echo("  • Google Tasks API")
    click.echo("  • Google Chat API (opcional, requiere Workspace)")
    click.echo()
    click.echo("1. Ve a https://console.cloud.google.com/apis/dashboard")
    click.echo("2. Crea un proyecto o selecciona uno existente")
    click.echo("3. Habilita las APIs desde 'Biblioteca'")
    click.echo("4. Ve a 'Credenciales' → 'Crear credenciales' → 'OAuth 2.0 Client ID'")
    click.echo("5. Tipo: 'Aplicación de escritorio'")
    click.echo("6. Descarga el JSON y guárdalo como credentials.json")

    if click.confirm("\n¿Abrir Google Cloud Console en el navegador?"):
        webbrowser.open("https://console.cloud.google.com/apis/dashboard")

    input("\nPulsa Enter cuando hayas descargado el credentials.json...")


def _step_credentials(project_dir: Path) -> None:
    click.echo()
    click.echo(click.style("Paso 2/6: Verificar credentials.json", bold=True))

    creds_path = project_dir / "credentials.json"
    if creds_path.exists():
        click.echo(f"  ✓ Encontrado: {creds_path}")
        return

    alt_locations = [
        Path.home() / "Downloads" / "credentials.json",
        Path.home() / "Descargas" / "credentials.json",
        Path.home() / "Downloads" / "client_secret_*.json",
    ]

    found = None
    for loc in alt_locations:
        matches = list(loc.parent.glob(loc.name))
        if matches:
            found = matches[0]
            break

    if found:
        click.echo(f"  Encontrado en {found}")
        if click.confirm("  ¿Copiarlo a la carpeta del proyecto?"):
            import shutil
            shutil.copy(found, creds_path)
            click.echo(f"  ✓ Copiado a {creds_path}")
            return

    click.echo(f"  Esperando credentials.json en: {creds_path}")
    click.echo("  Coloca el archivo y pulsa Enter para continuar...")
    input()


def _step_config(project_dir: Path) -> None:
    click.echo()
    click.echo(click.style("Paso 3/5: Configurar servicios", bold=True))

    services: dict[str, bool] = {
        "gmail":    click.confirm("  ¿Activar Gmail?", default=True),
        "calendar": click.confirm("  ¿Activar Calendar?", default=True),
        "tasks":    click.confirm("  ¿Activar Tasks?", default=True),
        "chat":     click.confirm("  ¿Activar Google Chat? (requiere Workspace)", default=False),
    }

    vip = click.prompt("  Remitentes VIP (email, separados por coma)", default="", show_default=False)
    work_start = click.prompt("  Inicio jornada laboral", default="09:00")
    work_end = click.prompt("  Fin jornada laboral", default="18:00")

    local_path = project_dir / "config.local.yaml"
    if local_path.exists():
        if not click.confirm(f"\n  {local_path.name} ya existe. ¿Sobrescribir?"):
            click.echo("  Saltado.")
            return

    config = yaml.safe_load(CONFIG_TEMPLATE)
    config["services"] = services
    config["gmail"]["vip_senders"] = [e.strip() for e in vip.split(",") if e.strip()]
    config["calendar"]["working_hours_start"] = work_start
    config["calendar"]["working_hours_end"] = work_end

    with open(local_path, "w") as f:
        yaml.dump(config, f, allow_unicode=True, default_flow_style=False)
    click.echo(f"  ✓ Guardado en {local_path}")


def _step_authenticate(project_dir: Path) -> None:
    click.echo()
    click.echo(click.style("Paso 4/5: Autenticación con Google", bold=True))

    if not click.confirm("  ¿Autorizar acceso a tu cuenta Google ahora?"):
        click.echo("  Saltado. Ejecuta 'daily-brief brief' cuando quieras.")
        return

    creds_file = str(project_dir / "credentials.json")
    token_file = str(project_dir / "token.pickle")

    try:
        from daily_brief.google_auth import get_credentials
        get_credentials(creds_file, token_file)
        click.echo("  ✓ Autenticado — token guardado para futuras ejecuciones")
    except FileNotFoundError:
        click.echo(f"  ✗ No se encontró {creds_file}")
        click.echo("    Coloca el credentials.json y ejecuta 'daily-brief brief'")
    except Exception as exc:
        click.echo(f"  ✗ Error: {exc}")

    # Test run
    if click.confirm("  ¿Probar un briefing ahora?"):
        import subprocess
        subprocess.run([
            str(project_dir / ".venv" / "bin" / "daily-brief"),
            "--config", str(project_dir / "config.yaml"),
            "brief",
        ])


def _step_autostart(project_dir: Path) -> None:
    click.echo()
    click.echo(click.style("Paso 5/5: Arranque automático (macOS)", bold=True))

    if sys.platform != "darwin":
        click.echo("  Solo disponible en macOS. Para Linux usa cron/systemd.")
        return

    if not click.confirm("  ¿Ejecutar el briefing cada día a las 8:00 AM?"):
        click.echo("  Saltado.")
        click.echo("  Para ejecutarlo manualmente, escribe: brief")
        return

    venv_bin = project_dir / ".venv" / "bin"
    config_path = project_dir / "config.yaml"
    log_dir = project_dir / "logs"
    log_dir.mkdir(exist_ok=True)

    wrapper_path = project_dir / "run_brief.sh"
    wrapper_content = WRAPPER_TEMPLATE.format(
        venv_bin=str(venv_bin),
        config_path=str(config_path),
    )
    with open(wrapper_path, "w") as f:
        f.write(wrapper_content)
    wrapper_path.chmod(0o755)

    plist_content = LAUNCHD_TEMPLATE.format(
        wrapper_script=str(wrapper_path),
        log_dir=str(log_dir),
    )

    plist_path = Path.home() / "Library" / "LaunchAgents" / "com.dailybrief.brief.plist"

    with open(plist_path, "w") as f:
        f.write(plist_content)

    click.echo(f"  ✓ Creado: {plist_path}")
    click.echo(f"  ✓ Script: {wrapper_path}")
    click.echo()
    click.echo("  Para activarlo ahora:")
    click.echo(f"    launchctl load {plist_path}")
    click.echo()
    click.echo("  Para desactivarlo:")
    click.echo(f"    launchctl unload {plist_path}")
    click.echo()
    click.echo(f"  Logs en: {log_dir}")
