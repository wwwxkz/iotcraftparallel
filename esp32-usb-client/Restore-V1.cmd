@echo off
setlocal
cd /d "%~dp0"
"..\..\study\.venv\Scripts\python.exe" deploy.py v1 && "..\..\study\.venv\Scripts\python.exe" deploy.py cold
if errorlevel 1 pause
