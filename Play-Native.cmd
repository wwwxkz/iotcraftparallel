@echo off
setlocal
cd /d "%~dp0esp32-usb-client"
if not exist ".venv\Scripts\python.exe" call Setup.cmd || exit /b 1
if not exist "private\ports.json" call Setup.cmd || exit /b 1
".venv\Scripts\python.exe" -c "import ziglang" 2>nul
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install ziglang==0.13.0 || exit /b 1
)
".venv\Scripts\python.exe" native_client.py %*
if errorlevel 1 (pause & exit /b 1)
