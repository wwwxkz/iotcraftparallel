@echo off
setlocal
cd /d "%~dp0"
".venv\Scripts\python.exe" benchmark.py
if errorlevel 1 pause
