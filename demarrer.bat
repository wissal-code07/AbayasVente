@echo off
chcp 65001 >nul
title Abayas Vente - Backend
cd /d "%~dp0abayas-backend"
where python >nul 2>nul || (echo Installez Python 3.10+ : https://www.python.org/downloads/ & pause & exit /b 1)
if not exist venv python -m venv venv
call venv\Scripts\activate.bat
python -m pip install --disable-pip-version-check -q -r requirements.txt || (pause & exit /b 1)
if not exist .env copy .env.example .env >nul
python manage.py init_projet || (pause & exit /b 1)
echo Backend : http://127.0.0.1:8000  (fermez la fenetre pour arreter)
python manage.py runserver 127.0.0.1:8000
