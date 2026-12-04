@echo off
cd /d "%~dp0"
title Dot - Setup

where python >nul 2>nul
if errorlevel 1 goto nopython

if not exist venv (
    echo Creating private Python environment...
    python -m venv venv
)
call venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 goto failed

if not exist .env copy .env.example .env >nul

echo.
echo ================================================================
echo  Install done. Two things left before Dot can work:
echo    1. Open the file ".env" in this folder (Notepad) and paste your
echo       ANTHROPIC_API_KEY after the = sign. Save it.
echo    2. Put your Google "credentials.json" in this folder
echo       (README.md, step 3 explains how to get it).
echo  Then double-click 2_Connect_Google.bat
echo ================================================================
pause
exit /b 0

:nopython
echo Python was not found.
echo Install it from https://www.python.org/downloads/
echo IMPORTANT: tick "Add python.exe to PATH" in the installer, then run this again.
pause
exit /b 1

:failed
echo Something went wrong installing packages. Check your internet connection and try again.
pause
exit /b 1
