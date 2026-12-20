@echo off
title RAM — Autonomous Personal AI Desktop Assistant
color 0B
cd /d "%~dp0"
echo.
echo   ╔═══════════════════════════════════════════════════════╗
echo   ║   A I S H U   ·   P E R S O N A L   A I   A G E N T   ║
echo   ║   Windows 11  +  Ubuntu WSL Integrated Edition        ║
echo   ╚═══════════════════════════════════════════════════════╝
echo.
python main.py %*
echo.
echo   [RAM] Core systems offline.
pause
