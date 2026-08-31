@echo off
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel% equ 0 (
    py -3 poller.py
) else (
    python poller.py
)

echo.
echo The poller stopped. Read the error above for more information.
pause
