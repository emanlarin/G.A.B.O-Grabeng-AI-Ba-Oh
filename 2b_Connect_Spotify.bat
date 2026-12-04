@echo off
cd /d "%~dp0"
title Dot - Connect Spotify

if not exist venv\Scripts\activate.bat (
    echo Run 1_Setup.bat first.
    pause
    exit /b 1
)
call venv\Scripts\activate.bat
echo A browser window will open. Sign in to Spotify and click Agree.
python main.py --auth-spotify
if errorlevel 1 (
    echo.
    echo That did not work. Check SPOTIFY_CLIENT_ID in .env and the Redirect URI in README.md, Spotify section.
) else (
    echo.
    echo Spotify connected. Restart Dot if it is running.
)
pause
