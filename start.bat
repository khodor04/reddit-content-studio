@echo off
title Reddit Content Studio
cd /d "%~dp0"
call venv\Scripts\activate
pip install -r requirements.txt -q
start "" http://localhost:5000
python app.py
pause
