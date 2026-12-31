@echo off
setlocal
cd /d "%~dp0"
"..\..\study\.venv\Scripts\python.exe" deploy.py game
if errorlevel 1 pause
