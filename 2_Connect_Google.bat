@echo off
cd /d "%~dp0"
title Dot - Connect Google

if not exist venv\Scripts\activate.bat (
    echo Run 1_Setup.bat first.
    pause
    exit /b 1
)
if not exist credentials.json (
    echo credentials.json is missing from this folder. See README.md, step 3.
    pause
    exit /b 1
)

call venv\Scripts\activate.bat
echo A browser window will open. Sign in and approve access.
echo If Google says "hasn't verified this app", click Advanced, then "Go to ... (unsafe)". That is expected for your own personal app.
python main.py --auth
pause
