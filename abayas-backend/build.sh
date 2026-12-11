#!/usr/bin/env bash
# Commande de build Render : ./build.sh
set -o errexit
pip install -r requirements.txt
python manage.py collectstatic --noinput
# Migrations + tailles, couleurs, catégories, wilayas + administrateur (ADMIN_EMAIL / ADMIN_PASSWORD)
python manage.py init_projet
