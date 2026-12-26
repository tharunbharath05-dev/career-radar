@echo off
cd /d "%~dp0"
where node >nul 2>nul || (echo Install Node.js 24 or newer from https://nodejs.org && pause && exit /b 1)
where python >nul 2>nul || (echo Install Python 3.12 or newer from https://python.org && pause && exit /b 1)
python scripts\local_radar.py
pause
