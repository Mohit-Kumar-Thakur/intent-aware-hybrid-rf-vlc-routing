@echo off
cd /d "%~dp0"
set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not exist "%PY%" set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if exist "..\.venv\Scripts\python.exe" set "PY=..\.venv\Scripts\python.exe"
"%PY%" -c "import urllib.request as u,json;assert 'MiniLM' in json.load(u.urlopen('http://127.0.0.1:8765/health',timeout=2))" 2>nul
if not errorlevel 1 (
  start "" "http://127.0.0.1:8765/"
  exit /b
)
"%PY%" -X utf8 server.py --open
if errorlevel 1 pause
