#!/usr/bin/env bash
set -e

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "⚙️  Daily Brief — Instalación"
echo "=============================="
echo ""

# Detect or choose Python
PYTHON=""
for candidate in python3.12 python3.11 python3.10 python3; do
    if command -v "$candidate" &>/dev/null; then
        version=$("$candidate" --version 2>&1 | grep -oE '[0-9]+\.[0-9]+' | head -1)
        major=$(echo "$version" | cut -d. -f1)
        minor=$(echo "$version" | cut -d. -f2)
        if [ "$major" -ge 3 ] && [ "$minor" -ge 9 ]; then
            PYTHON="$candidate"
            break
        fi
    fi
done

if [ -z "$PYTHON" ]; then
    echo "✗ No se encontró Python >= 3.9. Instálalo con: brew install python@3.12"
    exit 1
fi

echo "→ Usando $PYTHON ($($PYTHON --version))"

# Create venv
if [ ! -d "$PROJECT_DIR/.venv" ]; then
    echo "→ Creando entorno virtual..."
    "$PYTHON" -m venv "$PROJECT_DIR/.venv"
fi

# Activate and install
echo "→ Instalando dependencias..."
source "$PROJECT_DIR/.venv/bin/activate"
pip install --quiet --upgrade pip
pip install --quiet -e "$PROJECT_DIR"

echo ""
echo "✓ Instalación completada."
echo ""

# Suggest next steps
echo "Siguientes pasos:"
echo "  1. Coloca tu credentials.json de Google Cloud en:"
echo "     $PROJECT_DIR/credentials.json"
echo ""
echo "  2. Ejecuta el wizard de configuración:"
echo "     daily-brief setup"
echo ""
echo "  O salta al briefing directamente si ya tienes todo:"
echo "     daily-brief brief"
echo ""

# Optional: add alias
if [ -f "$HOME/.zshrc" ] || [ -f "$HOME/.bashrc" ]; then
    read -p "¿Añadir alias 'brief' a tu shell? (s/N) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Ss]$ ]]; then
        RC_FILE="$HOME/.zshrc"
        [ ! -f "$RC_FILE" ] && RC_FILE="$HOME/.bashrc"
        if ! grep -q "alias brief=" "$RC_FILE" 2>/dev/null; then
            echo "" >> "$RC_FILE"
            echo "# Daily Brief" >> "$RC_FILE"
            echo "alias brief='source $PROJECT_DIR/.venv/bin/activate && daily-brief --config $PROJECT_DIR/config.yaml brief'" >> "$RC_FILE"
            echo "✓ Alias añadido a $RC_FILE"
            echo "  Recarga tu terminal o ejecuta: source $RC_FILE"
        fi
    fi
fi
