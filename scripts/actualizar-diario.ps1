# Actualización diaria de Aleph (la lanza el Programador de tareas de Windows).
# Arranca la base de datos si hace falta, actualiza precios, fundamentales y tipos de cambio,
# y deja un registro en logs\actualizacion-AAAA-MM-DD.log

$raiz = Split-Path $PSScriptRoot -Parent
$herramientas = "$env:USERPROFILE\herramientas"
$pgdata = "$herramientas\pgdata"
$env:Path = "$env:Path;$herramientas\postgresql\bin;$env:USERPROFILE\.local\bin"
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUNBUFFERED = "1"  # escribir el registro a medida que avanza

$logs = Join-Path $raiz "logs"
New-Item -ItemType Directory -Force $logs | Out-Null
$log = Join-Path $logs ("actualizacion-{0:yyyy-MM-dd}.log" -f (Get-Date))
Start-Transcript -Path $log -Append | Out-Null

try {
    Write-Host "== Inicio: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"

    # 1. Base de datos
    & pg_ctl -D $pgdata status *> $null
    $arrancadaAqui = $false
    if ($LASTEXITCODE -ne 0) {
        & pg_ctl -D $pgdata -l "$pgdata\postgres.log" -o "-p 5432 -c listen_addresses=localhost" -w start
        $arrancadaAqui = $true
    }

    Set-Location (Join-Path $raiz "backend")
    uv run alembic upgrade head

    # 2. Precios de todo lo dado de alta (fondos, ETFs, acciones)
    uv run python -m app.cli update

    # 3. Fundamentales, analistas y tipos de cambio del universo español (~15 min)
    uv run python -m app.cli fundamentals es

    # 3b. Empresas que has añadido tú (pocas: cada día)
    uv run python -m app.cli fundamentals mine

    # 4. Informes anuales oficiales (segunda fuente). Solo descarga los que sean nuevos.
    uv run python -m app.cli esef es

    # 4b. Europa y EE. UU.: una vez por semana (sábados), para no saturar la fuente.
    if ((Get-Date).DayOfWeek -eq 'Saturday') {
        uv run python -m app.cli universe eu
        uv run python -m app.cli fundamentals eu --prices
        uv run python -m app.cli universe us
        uv run python -m app.cli fundamentals us --prices
        uv run python -m app.cli fx
    }

    # 5. Fondos y ETFs: composición, comisiones de la fuente y tipo del BCE
    uv run python -m app.cli funds

    # 5b. Panel de economía: tipos, inflación, paro, bolsas, divisas y materias primas
    uv run python -m app.cli macro

    # 5c. Estrategias en directo: si este mes aún no han comprado, compran
    uv run python -m app.cli strategies

    # 5d. Foto del patrimonio total del día
    uv run python -m app.cli wealth

    # 5e. Copia de seguridad de la base de datos (Documentos\Aleph\copias, las 14 últimas)
    uv run python -m app.cli backup

    # 6. Noticias: recoger titulares y analizarlos con la IA local (Ollama).
    & (Join-Path $PSScriptRoot "ollama.ps1")
    uv run python -m app.cli news es

    # 7. Alertas: si hay nuevas, notificación de Windows.
    $salida = uv run python -m app.cli alerts
    $salida
    $nuevas = 0
    if (($salida | Select-Object -Last 1) -match "ALERTAS_NUEVAS=(\d+)") { $nuevas = [int]$Matches[1] }
    if ($nuevas -gt 0) {
        $texto = if ($nuevas -eq 1) { "1 alerta nueva" } else { "$nuevas alertas nuevas" }
        & (Join-Path $PSScriptRoot "notificar.ps1") -Titulo "Aleph" -Texto "$texto. Ábrela para verlas."
    }

    # 8. Informe del mes anterior (solo la primera vez que se ejecuta en el mes).
    uv run python -m app.cli report --if-missing

    # 8a. Banco (si está conectado) y extractos nuevos en Descargas.
    uv run python -m app.cli bank

    # 8b. Excel con todo (Documentos\Aleph\Aleph.xlsx), al día con los precios de hoy.
    uv run python -m app.cli excel

    # 9. Demo publicada: copiarle los datos de mercado (si hay DEMO_DATABASE_URL en el .env).
    uv run python -m app.cli sync-demo

    # Si la base de datos la arrancó este script, se vuelve a parar para no dejarla encendida.
    if ($arrancadaAqui) { & pg_ctl -D $pgdata stop }
    Write-Host "== Fin: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
}
catch {
    Write-Host "ERROR: $_"
    exit 1
}
finally {
    Stop-Transcript | Out-Null
}

# Se borran los registros de más de 30 días.
Get-ChildItem $logs -Filter "actualizacion-*.log" |
    Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-30) } |
    Remove-Item
