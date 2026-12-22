@echo off
title Estado de la web
cd /d "%~dp0"
python -X utf8 herramientas\estado.py
if errorlevel 1 pause
