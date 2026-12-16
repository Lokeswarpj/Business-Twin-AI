$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location "$RepoRoot\backend"
..\.venv\Scripts\python.exe -m app.migrate
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
..\.venv\Scripts\python.exe -m app.data.seed --reset
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host "Seeded synthetic demo records reset cleanly (all optional consents OFF)."
