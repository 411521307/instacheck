# One-click launcher for the AI Lab Fact-Checker (Backend + Web App)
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
Write-Host "  API Health:  http://127.0.0.1:8000/api/health"
Write-Host ""
Write-Host "To stop everything, run: .\stop.ps1" -ForegroundColor Yellow
