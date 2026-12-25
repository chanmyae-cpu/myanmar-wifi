@echo off
title Myanmar WiFi - Compile & Flash ESP32
cd /d "%~dp0"
python tools\uploader.py --compile --flash
echo.
pause
