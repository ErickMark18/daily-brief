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
        <string>{venv_bin}/daily-brief</string>
        <string>--config</string>
        <string>{config_path}</string>
        <string>brief</string>
    </array>
    <key>WorkingDirectory</key>
    <string>{project_dir}</string>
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
    <key>EnvironmentVariables</key>
    <dict>
        <key>PATH</key>
        <string>/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:{venv_bin}</string>
        <key>HOME</key>
        <string>{home}</string>
    </dict>
</dict>
</plist>
"""


def run(project_dir: Path) -> None:
    click.echo()
    click.echo(click.style("⚙️  Daily Brief — Setup Wizard", bold=True, fg="cyan"))
    click.echo("=" * 50)

    _step_google_cloud(project_dir)
    _step_credentials(project_dir)
    _step_services()
    _step_config(project_dir)
    _step_install()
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


def _step_services() -> None:
    click.echo()
    click.echo(click.style("Paso 3/6: Seleccionar servicios", bold=True))
    click.echo()

    services: dict[str, bool] = {
        "gmail":    click.confirm("  ¿Activar Gmail?", default=True),
        "calendar": click.confirm("  ¿Activar Calendar?", default=True),
        "tasks":    click.confirm("  ¿Activar Tasks?", default=True),
        "chat":     click.confirm("  ¿Activar Google Chat? (requiere Workspace)", default=False),
    }

    if services["gmail"]:
        vip = click.prompt("  Remitentes VIP (email, separados por coma)", default="", show_default=False)
        services["vip_senders"] = [e.strip() for e in vip.split(",") if e.strip()]

    click.echo()
    click.echo(f"  Servicios: {', '.join(k for k, v in services.items() if v) or 'ninguno'}")

    _services_state = services


def _step_config(project_dir: Path) -> None:
    click.echo()
    click.echo(click.style("Paso 4/6: Generar configuración", bold=True))

    local_path = project_dir / "config.local.yaml"
    if local_path.exists():
        if not click.confirm("  config.local.yaml ya existe. ¿Sobrescribir?"):
            click.echo("  Saltado.")
            return

    config = yaml.safe_load(CONFIG_TEMPLATE)

    vip = click.prompt("  Remitentes VIP (email, separados por coma)", default="", show_default=False)
    config["gmail"]["vip_senders"] = [e.strip() for e in vip.split(",") if e.strip()]

    work_start = click.prompt("  Inicio jornada laboral", default="09:00")
    work_end = click.prompt("  Fin jornada laboral", default="18:00")
    config["calendar"]["working_hours_start"] = work_start
    config["calendar"]["working_hours_end"] = work_end

    with open(local_path, "w") as f:
        yaml.dump(config, f, allow_unicode=True, default_flow_style=False)
    click.echo(f"  ✓ Guardado en {local_path}")


def _step_install() -> None:
    click.echo()
    click.echo(click.style("Paso 5/6: Probar autenticación", bold=True))

    if not click.confirm("  ¿Probar la conexión con Google?"):
        click.echo("  Saltado. Puedes probar con 'daily-brief brief' más tarde.")
        return

    try:
        from daily_brief.google_auth import get_credentials
        creds = get_credentials()
        click.echo(f"  ✓ Autenticado — token guardado para futuras ejecuciones")
    except FileNotFoundError:
        click.echo("  ✗ No se encontró credentials.json. Colócalo y prueba con 'daily-brief brief'")
    except Exception as exc:
        click.echo(f"  ✗ Error: {exc}")


def _step_autostart(project_dir: Path) -> None:
    click.echo()
    click.echo(click.style("Paso 6/6: Arranque automático (macOS)", bold=True))

    if sys.platform != "darwin":
        click.echo("  Solo disponible en macOS. Para Linux usa cron/systemd.")
        return

    if not click.confirm("  ¿Ejecutar el briefing cada día a las 8:00 AM?"):
        click.echo("  Saltado. Puedes configurarlo después manualmente.")
        return

    venv_bin = Path(sys.executable).parent
    log_dir = project_dir / "logs"
    log_dir.mkdir(exist_ok=True)

    plist_content = LAUNCHD_TEMPLATE.format(
        venv_bin=str(venv_bin),
        config_path=str(project_dir / "config.yaml"),
        project_dir=str(project_dir),
        log_dir=str(log_dir),
        home=str(Path.home()),
    )

    plist_path = Path.home() / "Library" / "LaunchAgents" / "com.dailybrief.brief.plist"

    with open(plist_path, "w") as f:
        f.write(plist_content)

    click.echo(f"  ✓ Creado: {plist_path}")
    click.echo()
    click.echo("  Para cargarlo ahora:")
    click.echo(f"    launchctl load {plist_path}")
    click.echo()
    click.echo("  Para gestionarlo:")
    click.echo(f"    launchctl start com.dailybrief.brief")
    click.echo(f"    launchctl stop com.dailybrief.brief")
    click.echo(f"    launchctl unload {plist_path}")
    click.echo()
    click.echo(f"  Logs en: {log_dir}")
