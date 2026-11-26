@echo off
chcp 65001 >nul
title Conectar Galena con Instagram
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Abre Galena al menos una vez antes de conectar Instagram.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m scripts.conectar_instagram %*
pause
