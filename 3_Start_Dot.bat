@echo off
cd /d "%~dp0"
if not exist venv\Scripts\pythonw.exe (
    echo Run 1_Setup.bat first.
    pause
    exit /b 1
)
start "" venv\Scripts\pythonw.exe main.py
