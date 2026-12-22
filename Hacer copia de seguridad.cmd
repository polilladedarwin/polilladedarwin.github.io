@echo off
title Copia de seguridad
cd /d "%~dp0"
echo Escribe la carpeta donde guardarla, por ejemplo E:\Copias
echo o pulsa Intro para usar Documentos\Copias web Polilla
set /p DESTINO=
if "%DESTINO%"=="" (python -X utf8 herramientas\copia.py) else (python -X utf8 herramientas\copia.py --destino "%DESTINO%")
pause
