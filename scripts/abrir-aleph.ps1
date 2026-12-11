# Abre Aleph: arranca lo que falte (base de datos, backend y web) y lo abre en el navegador.
# Si ya está en marcha, solo abre el navegador. Es lo que ejecuta el acceso directo del escritorio.
$raiz = Split-Path $PSScriptRoot -Parent
$herramientas = "$env:USERPROFILE\herramientas"
$pgdata = "$herramientas\pgdata"
$env:Path = "$env:Path;$herramientas\node;$herramientas\postgresql\bin"
$web = "http://localhost:5173"

function Responde($url) {
    try { (Invoke-WebRequest $url -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200 } catch { $false }
}

Write-Host "Abriendo Aleph... (tras reiniciar el PC puede tardar 1-2 minutos)" -ForegroundColor Cyan

# 1. Base de datos
& pg_ctl -D $pgdata status *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "  Arrancando la base de datos"
    & pg_ctl -D $pgdata -l "$pgdata\postgres.log" -o "-p 5432 -c listen_addresses=localhost" -w start | Out-Null
}

# 2. Backend (la API). Ventana minimizada: si la cierras, Aleph deja de funcionar.
if (-not (Responde "http://localhost:8000/api/health")) {
    Write-Host "  Arrancando el backend"
    Start-Process powershell -WindowStyle Minimized -ArgumentList "-NoExit", "-Command",
        "`$host.UI.RawUI.WindowTitle = 'Aleph - backend (no cerrar)'; cd '$raiz\backend'; uv run alembic upgrade head; uv run uvicorn app.main:app --reload --port 8000"
}

# 3. Web
if (-not (Responde $web)) {
    Write-Host "  Arrancando la web"
    Start-Process powershell -WindowStyle Minimized -ArgumentList "-NoExit", "-Command",
        "`$host.UI.RawUI.WindowTitle = 'Aleph - web (no cerrar)'; `$env:Path += ';$herramientas\node'; cd '$raiz\frontend'; npm run dev"
}

# 4. Esperar a que respondan los dos (como mucho 4 minutos: tras reiniciar el PC la primera vez tarda más) y abrir el navegador.
$limite = (Get-Date).AddSeconds(240)
while (-not ((Responde "http://localhost:8000/api/health") -and (Responde $web))) {
    if ((Get-Date) -gt $limite) {
        Write-Host "Aleph tarda más de lo normal. Mira las ventanas minimizadas 'Aleph - ...' por si hay un error." -ForegroundColor Yellow
        Read-Host "Pulsa Enter para cerrar"
        exit 1
    }
    Start-Sleep -Seconds 2
}
Start-Process $web
Write-Host "Listo." -ForegroundColor Green
