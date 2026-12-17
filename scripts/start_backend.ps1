# Inicia el backend FastAPI usando el entorno virtual Python (.venv o venv)
$rootDir = Split-Path -Parent $PSScriptRoot
$backendDir = Join-Path $rootDir "backend"
$pythonExe = Join-Path $backendDir ".venv\Scripts\python.exe"
if (-not (Test-Path $pythonExe)) {
    $pythonExe = Join-Path $backendDir "venv\Scripts\python.exe"
}

if (-not (Test-Path $pythonExe)) {
    Write-Host "No se encontró entorno virtual en backend\.venv ni backend\venv." -ForegroundColor Red
    exit 1
}

Set-Location $backendDir
& $pythonExe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
