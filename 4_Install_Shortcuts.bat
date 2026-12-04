@echo off
cd /d "%~dp0"
title Dot - Install shortcuts
if not exist venv\Scripts\pythonw.exe (
    echo Run 1_Setup.bat first.
    pause
    exit /b 1
)
choice /m "Also start Dot automatically when Windows starts"
if errorlevel 2 (
    powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0make_shortcuts.ps1"
) else (
    powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0make_shortcuts.ps1" -Startup
)
echo.
echo Done. You now have a Dot icon on your Desktop and in the Start menu.
pause
