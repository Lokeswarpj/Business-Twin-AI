$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

Write-Host "==> Business Twin AI: Local Windows Setup"
if (-not (Test-Path "backend\.env")) {
    Copy-Item "backend\.env.example" "backend\.env"
    Write-Host "Created backend\.env from backend\.env.example"
}
if (-not (Test-Path "frontend\.env") -and (Test-Path "frontend\.env.example")) {
    Copy-Item "frontend\.env.example" "frontend\.env"
    Write-Host "Created frontend\.env from frontend\.env.example"
}

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    python -m venv .venv
}

.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt -r backend\requirements-dev.txt

Set-Location "$RepoRoot\frontend"
if (Test-Path "package-lock.json") {
    npm.cmd ci
} else {
    npm.cmd install
}
npx.cmd playwright install chromium
Set-Location $RepoRoot

Set-Location "$RepoRoot\backend"
..\.venv\Scripts\python.exe -m app.migrate
..\.venv\Scripts\python.exe -m app.data.seed --reset
..\.venv\Scripts\python.exe -m app.ml.train
Set-Location $RepoRoot

Write-Host "==> Setup complete. Launch with .\scripts\run.ps1"
