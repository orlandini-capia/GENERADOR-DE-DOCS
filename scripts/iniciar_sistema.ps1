# Inicia PostgreSQL local (.pgdata en puerto 5433), Backend FastAPI (8000) y Dashboard React (5173)
$ErrorActionPreference = "SilentlyContinue"
$rootDir = Split-Path -Parent $PSScriptRoot
$backendDir = Join-Path $rootDir "backend"
$frontendDir = Join-Path $rootDir "frontend"
$pgBin = "C:\Program Files\PostgreSQL\19\bin"
$pgData = Join-Path $rootDir ".pgdata"
$pgLog = Join-Path $pgData "pg.log"

$pythonExe = Join-Path $backendDir ".venv\Scripts\python.exe"
if (-not (Test-Path $pythonExe)) {
    $pythonExe = Join-Path $backendDir "venv\Scripts\python.exe"
}

function Test-PortOpen([int]$Port) {
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $iar = $client.BeginConnect("127.0.0.1", $Port, $null, $null)
        $wait = $iar.AsyncWaitHandle.WaitOne(500, $false)
        if ($wait -and $client.Connected) {
            $client.EndConnect($iar)
            return $true
        }
        return $false
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

Write-Host "=== Iniciando Sistema de Generacion de Documentos Juridicos IA-NLP ===" -ForegroundColor Cyan

# 1. PostgreSQL en puerto 5433 (.pgdata local) o Docker en 5432
if (Test-PortOpen 5433) {
    Write-Host "[1/3] PostgreSQL del proyecto ya esta activo en 127.0.0.1:5433." -ForegroundColor Green
} elseif ((Test-Path "$pgBin\pg_ctl.exe") -and (Test-Path "$pgData\PG_VERSION")) {
    Write-Host "[1/3] Iniciando PostgreSQL local (.pgdata) en puerto 5433..." -ForegroundColor Yellow
    & "$pgBin\pg_ctl.exe" -D $pgData -l $pgLog -o "-p 5433" start | Out-Null
    Start-Sleep -Seconds 2
    if (Test-PortOpen 5433) {
        Write-Host "      PostgreSQL activo en 127.0.0.1:5433." -ForegroundColor Green
    } else {
        Write-Host "      ERROR: No se pudo iniciar PostgreSQL en 5433. Revise .pgdata\pg.log" -ForegroundColor Red
    }
} else {
    Write-Host "[1/3] Intentando levantar PostgreSQL 16 con Docker Compose..." -ForegroundColor Yellow
    Set-Location $rootDir
    docker compose up -d postgres | Out-Null
    Start-Sleep -Seconds 3
}

# 2. Backend FastAPI (puerto 8000)
if (Test-PortOpen 8000) {
    Write-Host "[2/3] Backend FastAPI ya esta activo en http://127.0.0.1:8000." -ForegroundColor Green
} else {
    Write-Host "[2/3] Iniciando Backend FastAPI (puerto 8000)..." -ForegroundColor Yellow
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$backendDir'; & '$pythonExe' -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
    Start-Sleep -Seconds 3
}

# 3. Frontend React + Vite (puerto 5173)
if (Test-PortOpen 5173) {
    Write-Host "[3/3] Dashboard React ya esta activo en http://localhost:5173." -ForegroundColor Green
} else {
    Write-Host "[3/3] Iniciando Dashboard React + Vite (puerto 5173)..." -ForegroundColor Yellow
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$frontendDir'; npm run dev"
    Start-Sleep -Seconds 3
}

Write-Host "`nSistema listo en http://localhost:5173" -ForegroundColor Cyan
Start-Process "http://localhost:5173"
