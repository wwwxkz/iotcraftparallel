@echo off
setlocal
cd /d "%~dp0"
if not exist "private\ports.json" (
  call Setup.cmd || exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  call Setup.cmd || exit /b 1
)
".venv\Scripts\python.exe" resident_benchmark.py %*
if errorlevel 1 (pause & exit /b 1)
exit /b 0
