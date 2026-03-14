@echo off
:: Whisper Local — Silent Launcher
:: Double-click this file to start the tray app without a console window.
:: Requires: pip install -r requirements.txt (in the venv)

cd /d "%~dp0"

:: Try venv first, fall back to system Python
if exist "venv\Scripts\pythonw.exe" (
    start "" "venv\Scripts\pythonw.exe" tray_app.py
) else (
    start "" pythonw tray_app.py
)
