# start.ps1 — First-time setup + start FinBot backend and frontend.
# Run from the FinBot root:  .\start.ps1

$root     = Split-Path -Parent $MyInvocation.MyCommand.Path
$backend  = Join-Path $root "backend"
$frontend = Join-Path $root "frontend"

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "   FinBot - Setup & Start"                 -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

# ─────────────────────────────────────────────
# BACKEND SETUP
# ─────────────────────────────────────────────

Write-Host "[Backend] Checking virtual environment..." -ForegroundColor Yellow
$venvActivate = Join-Path $backend "venv\Scripts\Activate.ps1"
if (-not (Test-Path $venvActivate)) {
    Write-Host "[Backend] Creating virtual environment..." -ForegroundColor Yellow
    python -m venv "$backend\venv"
}

Write-Host "[Backend] Installing Python dependencies..." -ForegroundColor Yellow
& "$backend\venv\Scripts\python.exe" -m pip install -r "$backend\requirements.txt" --quiet

Write-Host "[Backend] Checking .env file..." -ForegroundColor Yellow
$envFile    = Join-Path $backend ".env"
$envExample = Join-Path $backend ".env.example"
if (-not (Test-Path $envFile)) {
    if (Test-Path $envExample) {
        Copy-Item $envExample $envFile
        Write-Host ""
        Write-Host "  *** ACTION REQUIRED ***" -ForegroundColor Red
        Write-Host "  .env created from .env.example" -ForegroundColor Red
        Write-Host "  Open backend\.env and fill in:" -ForegroundColor Red
        Write-Host "    DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME" -ForegroundColor White
        Write-Host "    GROQ_API_KEY" -ForegroundColor White
        Write-Host "    SECRET_KEY" -ForegroundColor White
        Write-Host ""
        Read-Host "Press Enter after editing .env to continue"
    } else {
        Write-Host "  WARNING: No .env or .env.example found in backend\" -ForegroundColor Red
        Write-Host "  Create backend\.env manually before continuing." -ForegroundColor Red
        Read-Host "Press Enter to continue anyway"
    }
} else {
    Write-Host "[Backend] .env found." -ForegroundColor Green
}

Write-Host "[Backend] Seeding database (safe to run multiple times)..." -ForegroundColor Yellow
& "$backend\venv\Scripts\python.exe" "$backend\scripts\seed_db.py"

# ─────────────────────────────────────────────
# FRONTEND SETUP
# ─────────────────────────────────────────────

Write-Host ""
Write-Host "[Frontend] Checking node_modules..." -ForegroundColor Yellow
$nodeModules = Join-Path $frontend "node_modules"
if (-not (Test-Path $nodeModules)) {
    Write-Host "[Frontend] Running npm install..." -ForegroundColor Yellow
    Push-Location $frontend
    npm install
    Pop-Location
} else {
    Write-Host "[Frontend] node_modules found, skipping install." -ForegroundColor Green
}

# ─────────────────────────────────────────────
# START SERVERS
# ─────────────────────────────────────────────

Write-Host ""
Write-Host "[1/2] Starting Backend on http://localhost:8000 ..." -ForegroundColor Green
Start-Process powershell -ArgumentList @(
    "-NoExit", "-Command",
    "cd '$backend'; .\venv\Scripts\Activate.ps1; uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"
) -WindowStyle Normal

Start-Sleep -Seconds 3

Write-Host "[2/2] Starting Frontend on http://localhost:3000 ..." -ForegroundColor Green
Start-Process powershell -ArgumentList @(
    "-NoExit", "-Command",
    "cd '$frontend'; npm run dev"
) -WindowStyle Normal

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "  Backend  : http://localhost:8000"        -ForegroundColor White
Write-Host "  API Docs : http://localhost:8000/docs"   -ForegroundColor White
Write-Host "  Frontend : http://localhost:3000"        -ForegroundColor White
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "  Close the opened windows to stop the servers." -ForegroundColor Yellow
Write-Host ""
