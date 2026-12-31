# Sets up Sahayak the first time, then starts it at http://localhost:8000
# Run:  powershell -ExecutionPolicy Bypass -File start.ps1
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User') + ';' + $env:Path
function Assert-Success($what) { if ($LASTEXITCODE -ne 0) { throw "$what failed. See the message above." } }

if (-not (Test-Path '.venv\Scripts\python.exe')) {
    Write-Host 'Installing Python libraries (first run only)...'
    python -m venv .venv; Assert-Success 'Creating the Python environment'
    .venv\Scripts\python -m pip install -q -r backend\requirements-dev.txt; Assert-Success 'Installing Python libraries'
}
if (-not (Test-Path 'backend\.env')) { Copy-Item 'backend\.env.example' 'backend\.env' }
if (-not (Test-Path 'Frontend\node_modules')) {
    Write-Host 'Installing web libraries (first run only)...'
    npm.cmd --prefix Frontend ci; Assert-Success 'Installing web libraries'
}
npm.cmd --prefix Frontend run build; Assert-Success 'Building the web app'
Write-Host 'Open http://localhost:8000   (press Ctrl+C here to stop)'
.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --port 8000
