@echo off
cd /d "%~dp0"
title Dot - Build .exe (optional, experimental)

if not exist venv\Scripts\activate.bat (
    echo Run 1_Setup.bat first.
    pause
    exit /b 1
)
call venv\Scripts\activate.bat
pip install pyinstaller
pyinstaller --noconsole --onefile --name Dot --collect-data googleapiclient --collect-submodules pynput main.py
echo.
echo Done. Dot.exe is in the "dist" folder.
echo Keep your .env and credentials.json in the SAME folder as Dot.exe.
pause
