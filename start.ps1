# One-click setup & launcher for InstaCheck (Backend + Web App)
$ErrorActionPreference = "SilentlyContinue"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

function Test-PortUp($url) {
  try {
    $r = Invoke-WebRequest -UseBasicParsing -Uri $url -TimeoutSec 2
    return $r.StatusCode -eq 200
  } catch {
    return $false
  }
}

# 1. Auto-install Python dependencies if missing (fresh ZIP setup)
python -c "import fastapi, uvicorn, cryptography, sklearn" 2>$null
if ($LASTEXITCODE -ne 0) {
  Write-Host "Installing Python dependencies (first-time setup)..." -ForegroundColor Cyan
  python -m pip install -r "$root\backend\requirements.txt"
}

# 2. Auto-install Web dependencies if missing (fresh ZIP setup)
if (-not (Test-Path "$root\web\node_modules")) {
  Write-Host "Installing Web dependencies (first-time setup)..." -ForegroundColor Cyan
  Push-Location "$root\web"
  npm.cmd install --no-fund --no-audit
  Pop-Location
}

# 3. Unlock .env from .env.enc if .env is missing
if ((-not (Test-Path "$root\.env")) -and (Test-Path "$root\.env.enc")) {
  Write-Host ""
  Write-Host "First-time key unlock (.env.enc -> .env)" -ForegroundColor Yellow
  python "$root\env_vault.py" decrypt
  if ($LASTEXITCODE -ne 0) {
    Write-Host "Could not unlock .env - continuing in offline/mock mode (scam ML still works!)." -ForegroundColor DarkYellow
  }
}

# 4. Start Backend & Web App
if (Test-PortUp "http://127.0.0.1:8000/api/health") {
  Write-Host "Backend already running on http://127.0.0.1:8000" -ForegroundColor Green
} else {
  Write-Host "Starting Backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
  Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root\backend'; python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
}

if (Test-PortUp "http://127.0.0.1:5173/") {
  Write-Host "Web App already running on http://127.0.0.1:5173" -ForegroundColor Green
} else {
  Write-Host "Starting Web App on http://127.0.0.1:5173 ..." -ForegroundColor Cyan
  Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root\web'; npm.cmd run dev -- --host 127.0.0.1"
}

Start-Sleep -Seconds 3
Write-Host ""
Write-Host "Ready! Open in Chrome:" -ForegroundColor Green
Write-Host "  Simple View: http://127.0.0.1:5173/?view=simple"
Write-Host "  Tech View:   http://127.0.0.1:5173/?view=tech"
Write-Host "  Extension:   Load '$root\extension' in chrome://extensions"
Write-Host ""
Write-Host "To stop everything, run stop.bat or .\stop.ps1" -ForegroundColor Yellow
