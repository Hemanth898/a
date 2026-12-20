@echo off
REM RAM Dependency Installer
REM Run as Administrator for best results

echo ============================================================
echo RAM - J.A.R.V.I.S. Mark X Dependency Installer
echo ============================================================
echo.

echo [1/4] Upgrading pip...
python -m pip install --upgrade pip setuptools wheel

echo.
echo [2/4] Installing Python dependencies from requirements.txt...
pip install -r requirements.txt

echo.
echo [3/4] Installing pywin32 post-install (required for Windows integration)...
python -m pip install pywin32
python Scripts/pywin32_postinstall.py -install 2>nul || echo "Post-install may need admin rights"

echo.
echo [4/4] Verifying installation...
python test_installation.py

echo.
echo ============================================================
echo Installation complete!
echo ============================================================
echo.
echo Next steps:
echo 1. Ensure Ollama is running: ollama serve
echo 2. Copy .env.example to .env and add your GEMINI_API_KEY (optional)
echo 3. Run RAM: python main.py
echo 4. Or with dashboard: python main.py --gui
echo.
echo For auto-start on Windows logon: python main.py --setup-startup
echo.
pause