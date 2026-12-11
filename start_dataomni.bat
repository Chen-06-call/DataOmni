@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Project .venv not found. See docs\README.md.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -X utf8 -B src\ui\main_gui.py
if errorlevel 1 pause
