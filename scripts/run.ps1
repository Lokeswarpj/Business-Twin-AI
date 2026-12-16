$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

function Test-PortFree($Port) {
    $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    return ($null -eq $conn)
}

if (-not (Test-PortFree 8000)) {
    Write-Error "Port 8000 is already in use. Stop the existing process before running."
    exit 1
}
if (-not (Test-PortFree 5173)) {
    Write-Error "Port 5173 is already in use. Stop the existing process before running."
    exit 1
}

Write-Host "Starting backend (http://127.0.0.1:8000) and frontend (http://127.0.0.1:5173)..."
$backendProc = Start-Process -FilePath "$RepoRoot\.venv\Scripts\python.exe" -ArgumentList "-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8000" -WorkingDirectory "$RepoRoot\backend" -PassThru
$frontendProc = Start-Process -FilePath "npm.cmd" -ArgumentList "run","dev","--","--host","127.0.0.1","--port","5173" -WorkingDirectory "$RepoRoot\frontend" -PassThru

Write-Host "Backend PID: $($backendProc.Id) | Frontend PID: $($frontendProc.Id)"
Write-Host "Press Ctrl+C to stop both services."

try {
    Wait-Process -Id $backendProc.Id, $frontendProc.Id
} finally {
    Stop-Process -Id $backendProc.Id -Force -ErrorAction SilentlyContinue
    Stop-Process -Id $frontendProc.Id -Force -ErrorAction SilentlyContinue
}
