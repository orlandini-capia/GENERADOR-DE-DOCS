# Detiene limpiamente Backend (8000), Frontend (5173) y PostgreSQL del proyecto (.pgdata en 5433)
$rootDir = Split-Path -Parent $PSScriptRoot
$pgBin = "C:\Program Files\PostgreSQL\19\bin"
$pgData = Join-Path $rootDir ".pgdata"

Write-Host "Deteniendo servicios del sistema..." -ForegroundColor Yellow

foreach ($port in @(8000, 5173)) {
    $conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    foreach ($c in $conns) {
        Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue
    }
}

if ((Test-Path "$pgBin\pg_ctl.exe") -and (Test-Path "$pgData\postmaster.pid")) {
    & "$pgBin\pg_ctl.exe" -D $pgData stop -m fast | Out-Null
}

Write-Host "Todos los servicios del proyecto (PostgreSQL 5433, Backend 8000 y Frontend 5173) fueron detenidos." -ForegroundColor Green
