@echo off
title Myanmar WiFi - Update Repo & Tools
cd /d "%~dp0"
python tools\uploader.py --update
echo.
pause
