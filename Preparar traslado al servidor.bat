@echo off
chcp 65001 >nul
title Preparar traslado de Galena al servidor
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Abre Galena al menos una vez antes.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m scripts.preparar_traslado
pause
