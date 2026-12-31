@echo off
setlocal
cd /d "%~dp0"
if not exist "private\lab.py" (
  echo This command requires the original lab backups. No device changed.
  pause
  exit /b 1
)
"..\..\study\.venv\Scripts\python.exe" private\lab.py v1 && "..\..\study\.venv\Scripts\python.exe" private\lab.py cold
if errorlevel 1 (pause & exit /b 1)
exit /b 0
