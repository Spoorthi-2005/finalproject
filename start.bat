@echo off
echo ========================================
echo   PQBank Quick Start
echo ========================================
echo.

:: Check if Python is available
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.8+ and try again
    pause
    exit /b 1
)

:: Start Backend Server
echo [1/3] Starting Backend Server...
echo URL: http://127.0.0.1:8000
echo Press Ctrl+C to stop the server
echo.

cd /d "%~dp0"
start "Backend Server" cmd /k "uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"

:: Wait a moment for server to start
timeout /t 3 >nul

:: Open Browser to Main Dashboard
echo [2/3] Opening Sender Dashboard...
start http://127.0.0.1:8000/sender.html

:: Instructions
echo.
echo [3/3] Quick Instructions:
echo   - Server running at: http://127.0.0.1:8000
echo   - ML Training: python train_rf_optimized.py
echo   - Contract Deploy: http://127.0.0.1:8000/deploy.html
echo   - Analysis Page: http://127.0.0.1:8000/analysis.html
echo.
echo Press any key to open the full QUICKSTART guide...
pause >nul
start QUICKSTART.md

echo.
echo ========================================
echo   PQBank is running!
echo ========================================
pause
