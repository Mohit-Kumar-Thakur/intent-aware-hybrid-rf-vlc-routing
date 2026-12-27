@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  echo An environment already exists. Use Launch.cmd or extract a fresh copy.
  pause
  exit /b 1
)
py -3.12 -m venv .venv || goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto failed
".venv\Scripts\python.exe" -X utf8 fetch_model.py || goto failed
".venv\Scripts\python.exe" -X utf8 verify_interface.py || goto failed
call Launch.cmd
exit /b
:failed
echo Setup failed. Check that Python 3.12 and its Windows launcher are installed and internet access is available for pip.
pause
exit /b 1
