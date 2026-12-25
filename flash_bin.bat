@echo off
title Myanmar WiFi - Instant .bin Flasher
cd /d "%~dp0"
python tools\uploader.py --flash
echo.
pause
