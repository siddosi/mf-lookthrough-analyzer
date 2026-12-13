# Launch FastAPI Backend + Next.js Frontend for LookThrough.AI
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Starting FastAPI backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Start-Process -FilePath "$root\.venv\Scripts\python.exe" -ArgumentList "-m", "uvicorn", "backend.api.main:app", "--host", "127.0.0.1", "--port", "8000" -WorkingDirectory $root

Write-Host "Starting Next.js frontend on http://localhost:3000 ..." -ForegroundColor Green
Set-Location "$root\frontend"
& "C:\Program Files\nodejs\npm.cmd" run start
