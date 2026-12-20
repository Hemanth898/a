@echo off
REM RAM / JARVIS Launcher
REM Starts Ollama server (if not running) then launches RAM

echo ============================================================
echo Starting RAM - J.A.R.V.I.S. Mark X
echo ============================================================

REM Check if Ollama is running
curl -s http://localhost:11434/api/tags >nul 2>&1
if %errorlevel% neq 0 (
    echo [INFO] Starting Ollama server...
    start /b ollama serve
    echo [INFO] Waiting for Ollama to be ready...
    timeout /t 3 >nul
) else (
    echo [OK] Ollama server already running
)

REM Launch RAM
echo [INFO] Launching RAM...
python main.py %*

echo.
echo RAM has stopped.
pause