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

function Refresh-NodePath {
  $machinePath = [Environment]::GetEnvironmentVariable("Path", "Machine")
  $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
  $extra = @("C:\Program Files\nodejs", "$env:LOCALAPPDATA\Programs\nodejs")
  $wingetNode = Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\OpenJS.NodeJS.LTS*" -Directory -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($wingetNode) {
    $sub = Get-ChildItem $wingetNode.FullName -Directory -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($sub) { $extra += $sub.FullName }
  }
  $env:Path = ($extra + $machinePath + $userPath) -join ";"
}

# 0. Auto-install Node.js LTS if npm.cmd is missing (fresh lab PC)
if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
  Refresh-NodePath
}
if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
  if (Get-Command winget -ErrorAction SilentlyContinue) {
    Write-Host "Node.js not found. Installing Node.js LTS automatically (one-time)..." -ForegroundColor Cyan
    winget install -e --id OpenJS.NodeJS.LTS --accept-package-agreements --accept-source-agreements
    Refresh-NodePath
  }
}
$npmExe = (Get-Command npm.cmd -ErrorAction SilentlyContinue).Source
if (-not $npmExe) {
  Write-Host "Node.js is still not detected. Install Node.js LTS from https://nodejs.org/ and run start.bat again." -ForegroundColor Red
  exit 1
}

# 1. Auto-install Python dependencies if missing (fresh ZIP setup)
python -c "import fastapi, uvicorn, cryptography, sklearn, ddgs, trafilatura, httpx" 2>$null
if ($LASTEXITCODE -ne 0) {
  Write-Host "Installing Python dependencies (first-time setup)..." -ForegroundColor Cyan
  python -m pip install -r "$root\backend\requirements.txt"
}

# 2. Auto-install Web dependencies if missing (fresh ZIP setup)
if (-not (Test-Path "$root\web\node_modules")) {
  Write-Host "Installing Web dependencies (first-time setup)..." -ForegroundColor Cyan
  Push-Location "$root\web"
  & $npmExe install --no-fund --no-audit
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
  Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root\web'; & '$npmExe' run dev -- --host 127.0.0.1"
}

for ($i = 0; $i -lt 10; $i++) {
  if ((Test-PortUp "http://127.0.0.1:8000/api/health") -and (Test-PortUp "http://127.0.0.1:5173/")) { break }
  Start-Sleep -Seconds 1
}
$apiOk = Test-PortUp "http://127.0.0.1:8000/api/health"
$webOk = Test-PortUp "http://127.0.0.1:5173/"
Write-Host ""
Write-Host ("Backend (:8000): " + $(if ($apiOk) { "ONLINE" } else { "OFFLINE - check the Backend PowerShell window for errors!" })) -ForegroundColor $(if ($apiOk) { "Green" } else { "Red" })
Write-Host ("Web App (:5173): " + $(if ($webOk) { "ONLINE" } else { "OFFLINE - check the Web PowerShell window for errors!" })) -ForegroundColor $(if ($webOk) { "Green" } else { "Red" })
Write-Host ""
Write-Host "Open in Chrome:" -ForegroundColor Green
Write-Host "  Simple View: http://127.0.0.1:5173/?view=simple"
Write-Host "  Tech View:   http://127.0.0.1:5173/?view=tech"
Write-Host "  Demo Page:   http://127.0.0.1:5173/demo.html"
Write-Host "  Extension:   Load '$root\extension' in chrome://extensions"
Write-Host ""
Write-Host "To stop everything, run stop.bat or .\stop.ps1" -ForegroundColor Yellow
Start-Process "http://127.0.0.1:5173/?view=simple"
