@echo off
chcp 65001 >nul
title Galena
cd /d "%~dp0"

rem ---- Python ----
set "PY="
rem Python portable incluido en la carpeta, si existe
if exist "python\python.exe" set "PY=python\python.exe"
if not defined PY ( where py >nul 2>nul && set "PY=py -3" )
if not defined PY ( where python >nul 2>nul && set "PY=python" )
if not defined PY (
  echo.
  echo Falta Python en este equipo.
  echo Se va a abrir la pagina de descarga. Al instalarlo, marca la casilla
  echo "Add python.exe to PATH" y despues vuelve a abrir Galena.
  start https://www.python.org/downloads/
  pause
  exit /b 1
)

rem ---- Entorno y librerias (solo la primera vez) ----
if not exist ".venv\Scripts\python.exe" (
  echo Preparando Galena por primera vez. Puede tardar unos minutos...
  %PY% -m venv .venv || ( echo. & echo No se ha podido crear el entorno de Python. & echo Instala Python desde https://www.python.org/downloads/ marcando "Add python.exe to PATH". & echo Si ya lo tienes, puede que Windows este usando el acceso directo de la Microsoft Store: & echo desactivalo en Configuracion, Aplicaciones, Alias de ejecucion de aplicaciones. & pause & exit /b 1 )
)
if not exist ".venv\instalado.txt" (
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt || ( echo No se han podido instalar las librerias. Comprueba la conexion a internet. & pause & exit /b 1 )
  echo ok> ".venv\instalado.txt"
)

".venv\Scripts\python.exe" iniciar.py
pause
