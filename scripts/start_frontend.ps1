# Inicia el Dashboard React + Vite en http://localhost:5173
$rootDir = Split-Path -Parent $PSScriptRoot
Set-Location (Join-Path $rootDir "frontend")
npm run dev
