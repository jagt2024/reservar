#!/usr/bin/env bash
# Instalación en Mac / Linux:  bash instalar.sh
set -e
cd "$(dirname "$0")"

command -v python3 >/dev/null 2>&1 || { echo "Instala Python 3.10 o superior desde https://www.python.org"; exit 1; }

echo "==> Creando entorno virtual (.venv)"
python3 -m venv .venv
source .venv/bin/activate

echo "==> Instalando dependencias"
python -m pip install --upgrade pip
pip install -r requirements.txt

if [ ! -f .streamlit/secrets.toml ]; then
  cp .streamlit/secrets.toml.example .streamlit/secrets.toml
  echo "==> Se creó .streamlit/secrets.toml: ábrelo y completa tus datos de Turso y Gmail."
fi

echo
echo "Listo. Para ejecutar la app:"
echo "  source .venv/bin/activate && streamlit run app.py"
