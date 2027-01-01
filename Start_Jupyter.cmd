@echo off
setlocal
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto dependencies
py -3.12 -m venv .venv || goto fail
:dependencies
if exist ".venv\notebook-ready.txt" goto model
"%PY%" -m pip install -r requirements-notebooks.txt || goto fail
echo Installed> .venv\notebook-ready.txt
:model
"%PY%" -X utf8 Manuscript_Router\fetch_model.py || goto fail
"%PY%" -m jupyter lab --ServerApp.ip=127.0.0.1 notebooks\03_proposed_framework.ipynb
if errorlevel 1 goto fail
exit /b 0
:fail
echo Check the Python 3.12 installation, available disk space and network connection.
echo See START_HERE.md for manual setup and the full study instructions.
pause
exit /b 1
