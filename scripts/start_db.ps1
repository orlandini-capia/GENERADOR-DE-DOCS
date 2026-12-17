# Inicia PostgreSQL local (.pgdata en puerto 5433) o Docker Compose si no hay binario local
$rootDir = Split-Path -Parent $PSScriptRoot
$pgBin = "C:\Program Files\PostgreSQL\19\bin"
$pgData = Join-Path $rootDir ".pgdata"
$pgLog = Join-Path $pgData "pg.log"

if (Test-Path "$pgBin\pg_ctl.exe") {
    if (Test-Path "$pgData\PG_VERSION") {
        & "$pgBin\pg_ctl.exe" -D $pgData -l $pgLog -o "-p 5433" start
        Write-Host "PostgreSQL local activo en 127.0.0.1:5433 (BD: documentos_juridicos)" -ForegroundColor Green
        exit 0
    }
}

Set-Location $rootDir
docker compose up -d postgres
Write-Host "PostgreSQL 16 (Docker) activo en 127.0.0.1:5432 (BD: documentos_juridicos)" -ForegroundColor Green
