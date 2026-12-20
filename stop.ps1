# Stop the AI Lab Fact-Checker Backend & Web App processes
$stopped = 0

Get-CimInstance Win32_Process | Where-Object {
  ($_.CommandLine -match 'uvicorn\s+app\.main:app') -or
  ($_.CommandLine -match 'ailabfinal\\web\\node_modules\\.*vite') -or
  ($_.CommandLine -match 'vite\s+--host\s+127\.0\.0\.1')
} | ForEach-Object {
  Write-Host "Stopping PID $($_.ProcessId): $($_.Name)" -ForegroundColor Yellow
  Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
  $stopped++
}

if ($stopped -eq 0) {
  Write-Host "No running Fact-Checker servers found." -ForegroundColor Green
} else {
  Write-Host "Stopped $stopped process(es)." -ForegroundColor Green
}
