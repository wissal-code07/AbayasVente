#!/usr/bin/env bash
# Lance le backend Django (macOS / Linux).
set -e
cd "$(dirname "$0")/abayas-backend"
PY=$(command -v python3 || command -v python)
[ -d venv ] || "$PY" -m venv venv
source venv/bin/activate
python -m pip install --disable-pip-version-check -q -r requirements.txt
[ -f .env ] || cp .env.example .env
python manage.py init_projet
echo "Backend : http://127.0.0.1:8000  (Ctrl+C pour arrêter)"
python manage.py runserver 127.0.0.1:8000
