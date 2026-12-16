# Verificacion completa del proyecto. Uso (desde la raíz, con `docker compose up` corriendo):
#   powershell -ExecutionPolicy Bypass -File scripts\verificar.ps1
# Backend: ruff + pytest dentro del contenedor (BD de pruebas aparte: tenis_pos_test).
# Frontend: TypeScript + ESLint + build de producción.
$ErrorActionPreference = "Continue"
$raiz = Split-Path -Parent $PSScriptRoot
$fallos = @()

function Invoke-Paso([string]$nombre, [scriptblock]$accion) {
    Write-Host "`n=== $nombre ===" -ForegroundColor Cyan
    & $accion
    if ($LASTEXITCODE -ne 0) { $script:fallos += $nombre }
}

Push-Location $raiz
try {
    Invoke-Paso "Backend: ruff" { docker compose exec -T backend ruff check app tests }
    Invoke-Paso "Backend: migraciones al dia (alembic check)" { docker compose exec -T backend alembic check }
    Invoke-Paso "Backend: pytest" { docker compose exec -T backend pytest -p no:warnings }

    Push-Location (Join-Path $raiz "frontend")
    try {
        Invoke-Paso "Frontend: TypeScript" { npx tsc --noEmit }
        Invoke-Paso "Frontend: ESLint" { npx eslint }
        Invoke-Paso "Frontend: build" { npm run build }
    } finally { Pop-Location }
} finally { Pop-Location }

Write-Host ""
if ($fallos.Count -eq 0) {
    Write-Host "Todo en verde." -ForegroundColor Green
} else {
    Write-Host ("Fallaron: " + ($fallos -join ", ")) -ForegroundColor Red
    exit 1
}
