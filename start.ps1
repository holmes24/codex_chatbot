# Starts the backend (port 8000) and frontend (port 5173) in separate windows.
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backend = Join-Path $root "backend"
$frontend = Join-Path $root "frontend"

if (-not (Test-Path (Join-Path $backend ".venv"))) {
    py -3.12 -m venv (Join-Path $backend ".venv")
    & (Join-Path $backend ".venv\Scripts\pip.exe") install -r (Join-Path $backend "requirements.txt")
}
if (-not (Test-Path (Join-Path $frontend "node_modules"))) {
    Push-Location $frontend; npm install; Pop-Location
}

Start-Process powershell -WorkingDirectory $backend -ArgumentList "-NoExit", "-Command", ".venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
Start-Process powershell -WorkingDirectory $frontend -ArgumentList "-NoExit", "-Command", "npm run dev"
Write-Host "Backend:  http://127.0.0.1:8000  (docs: /docs)"
Write-Host "Frontend: http://localhost:5173"
