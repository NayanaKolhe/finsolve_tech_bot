@echo off
title FinBot Launcher
setlocal

set ROOT=%~dp0
set BACKEND=%ROOT%backend
set FRONTEND=%ROOT%frontend

echo.
echo ==========================================
echo   FinBot - Setup ^& Start
echo ==========================================
echo.

:: ─────────────────────────────────────────────
:: BACKEND SETUP
:: ─────────────────────────────────────────────

echo [Backend] Checking virtual environment...
if not exist "%BACKEND%\venv\Scripts\activate.bat" (
    echo [Backend] Creating virtual environment...
    python -m venv "%BACKEND%\venv"
)

echo [Backend] Installing Python dependencies...
call "%BACKEND%\venv\Scripts\activate.bat"
pip install -r "%BACKEND%\requirements.txt" --quiet

echo [Backend] Checking .env file...
if not exist "%BACKEND%\.env" (
    if exist "%BACKEND%\.env.example" (
        copy "%BACKEND%\.env.example" "%BACKEND%\.env" > nul
        echo.
        echo  *** ACTION REQUIRED ***
        echo  .env file created from .env.example
        echo  Please open backend\.env and fill in:
        echo    - DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME
        echo    - GROQ_API_KEY
        echo    - SECRET_KEY
        echo.
        pause
    ) else (
        echo  WARNING: No .env or .env.example found in backend\
        echo  Create backend\.env manually before continuing.
        pause
    )
) else (
    echo [Backend] .env found.
)

echo [Backend] Seeding database (safe to run multiple times)...
python "%BACKEND%\scripts\seed_db.py"

:: ─────────────────────────────────────────────
:: FRONTEND SETUP
:: ─────────────────────────────────────────────

echo.
echo [Frontend] Checking node_modules...
if not exist "%FRONTEND%\node_modules" (
    echo [Frontend] Running npm install...
    cd /d "%FRONTEND%"
    npm install
) else (
    echo [Frontend] node_modules found, skipping install.
)

:: ─────────────────────────────────────────────
:: START SERVERS
:: ─────────────────────────────────────────────

echo.
echo [1/2] Starting Backend on http://localhost:8000 ...
start "FinBot Backend" cmd /k "cd /d %BACKEND% && venv\Scripts\activate && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"

timeout /t 3 /nobreak > nul

echo [2/2] Starting Frontend on http://localhost:3000 ...
start "FinBot Frontend" cmd /k "cd /d %FRONTEND% && npm run dev"

echo.
echo ==========================================
echo   Backend  : http://localhost:8000
echo   API Docs : http://localhost:8000/docs
echo   Frontend : http://localhost:3000
echo ==========================================
echo.
echo   Close the opened terminal windows to stop the servers.
echo.
pause
