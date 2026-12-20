@echo off
title Stop RAM Assistant
echo Stopping RAM Assistant...
cd /d "%~dp0"
python main.py --stop
timeout /t 2 >nul
