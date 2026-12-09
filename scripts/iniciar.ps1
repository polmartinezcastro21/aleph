# Arranca la base de datos, el backend y el frontend de Cartera.
# Uso: .\scripts\iniciar.ps1   (y abre http://localhost:5173)

$raiz = Split-Path $PSScriptRoot -Parent
$herramientas = "$env:USERPROFILE\herramientas"
$pgdata = "$herramientas\pgdata"
$env:Path = "$env:Path;$herramientas\node;$herramientas\postgresql\bin"

# 1. Base de datos (si no está ya arrancada)
& pg_ctl -D $pgdata status *> $null
if ($LASTEXITCODE -ne 0) {
    & pg_ctl -D $pgdata -l "$pgdata\postgres.log" -o "-p 5432 -c listen_addresses=localhost" -w start
}

# 2. Backend (API) en una ventana nueva, en http://localhost:8000
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$raiz\backend'; uv run alembic upgrade head; Write-Host 'Actualizando precios...'; uv run python -m app.cli update; uv run uvicorn app.main:app --reload --port 8000"

# 3. Frontend en una ventana nueva, en http://localhost:5173
Start-Process powershell -ArgumentList "-NoExit", "-Command", "`$env:Path += ';$herramientas\node'; cd '$raiz\frontend'; npm run dev"

Write-Host "Listo. Abre http://localhost:5173 (la documentación de la API está en http://localhost:8000/docs)"
