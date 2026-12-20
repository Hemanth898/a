@echo off
title RAM — Windows 11 Startup Configuration
color 0B
cd /d "%~dp0"
echo.
echo   ╔═══════════════════════════════════════════════════════╗
echo   ║   A I S H U   ·   A U T O - S T A R T   S E T U P     ║
echo   ╚═══════════════════════════════════════════════════════╝
echo.
echo Enabling RAM automatic background startup on Windows logon...
python main.py --setup-startup
echo.
echo RAM will now launch automatically in background when you sign in.
echo To remove auto-start later, run: python main.py --remove-startup
echo.
pause
