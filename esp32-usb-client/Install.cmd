@echo off
setlocal
cd /d "%~dp0"
if exist "private\lab.py" (
  "..\..\study\.venv\Scripts\python.exe" private\lab.py game
) else (
  call Setup.cmd --flash %*
)
if errorlevel 1 (pause & exit /b 1)
exit /b 0
