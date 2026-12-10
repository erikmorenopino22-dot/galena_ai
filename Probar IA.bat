@echo off
chcp 65001 >nul
title Probar la IA de Galena
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Abre Galena al menos una vez antes de probar la IA.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m scripts.probar_ia
pause
