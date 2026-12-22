@echo off
title La web en mi ordenador (no publicada)
cd /d "%~dp0"
python -X utf8 herramientas\construir.py --borradores --ver
pause
