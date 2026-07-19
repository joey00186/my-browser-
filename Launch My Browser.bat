@echo off
title My Browser
cd /d "%~dp0"

set "PYW=%LocalAppData%\Python\bin\pythonw.exe"
set "PY=%LocalAppData%\Python\bin\python.exe"
if not exist "%PYW%" set "PYW=pythonw"
if not exist "%PY%" set "PY=python"

where %PYW% >nul 2>&1
if errorlevel 1 (
  echo Python not found. Install from https://www.python.org/downloads/
  echo Then run:  pip install -r requirements.txt
  pause
  exit /b 1
)

"%PY%" -c "import PyQt6.QtWebEngineWidgets" 2>nul
if errorlevel 1 (
  echo Installing required packages first...
  "%PY%" -m pip install -r "%~dp0requirements.txt"
)

start "" "%PYW%" "%~dp0browser.py"
exit /b 0
