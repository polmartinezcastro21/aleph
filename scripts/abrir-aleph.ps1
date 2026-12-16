# Abre Aleph en Google Chrome, sin ventanas: arranca lo que falte en segundo plano.
# - La base de datos y un único servidor (la API, que además sirve la web ya compilada).
# - Si has cambiado el código de la web, la vuelve a compilar antes.
# Lo ejecuta el acceso directo «Aleph» del escritorio (a través de abrir-aleph.vbs, que lo oculta).
# Con -SinVentana solo lo enciende, sin abrir nada: así arranca al iniciar sesión (arrancar-aleph.vbs).
param([switch]$SinVentana)
$raiz = Split-Path $PSScriptRoot -Parent
$herramientas = "$env:USERPROFILE\herramientas"
$pgdata = "$herramientas\pgdata"
$env:Path = "$env:Path;$herramientas\node;$herramientas\postgresql\bin"
$url = "http://localhost:8000"
$logs = "$raiz\logs"
New-Item -ItemType Directory -Force $logs | Out-Null

function Responde($u) {
    try { (Invoke-WebRequest $u -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200 } catch { $false }
}
function Avisa($texto) { & "$PSScriptRoot\notificar.ps1" -Titulo "Aleph" -Texto $texto }
function Chrome($u) {
    $chrome = @("$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
                "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
                "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
    # Si Aleph está instalada como aplicación de Chrome, se abre esa (ventana e icono propios).
    $app = Get-ChildItem "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Chrome Apps\Aleph*.lnk",
        "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Aplicaciones de Chrome\Aleph*.lnk" -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($app) { Start-Process $app.FullName; return }
    # Si no, una ventana de Chrome sin pestañas ni barra de direcciones, como una aplicación.
    if ($chrome) { Start-Process $chrome "--app=$u" } else { Start-Process $u }  # sin Chrome, el navegador de siempre
}

# ¿Ya está en marcha? Entonces solo se abre.
if (Responde $url) { if (-not $SinVentana) { Chrome $url }; exit }
# Mientras Claude trabaja en el código, la web va en el puerto 5173 (el backend no la sirve).
if ((Responde "$url/api/health") -and (Responde "http://localhost:5173")) { Chrome "http://localhost:5173"; exit }

if (-not $SinVentana) { Avisa "Abriendo Aleph… (tras reiniciar el PC tarda un minuto o dos)" }

# 1. Base de datos
& pg_ctl -D $pgdata status *> $null
if ($LASTEXITCODE -ne 0) {
    # Se lanza aparte y se espera aquí: si se esperase a pg_ctl directamente, PowerShell se quedaba
    # colgado para siempre (la base de datos sigue viva con su salida abierta).
    Start-Process pg_ctl -ArgumentList "-D", "`"$pgdata`"", "-l", "`"$pgdata\postgres.log`"", "-o", "`"-p 5432 -c listen_addresses=localhost`"", "start" -WindowStyle Hidden
    $hasta = (Get-Date).AddMinutes(2)
    do {
        Start-Sleep -Seconds 1
        & pg_isready -h localhost -p 5432 *> $null
    } while ($LASTEXITCODE -ne 0 -and (Get-Date) -lt $hasta)
}

# 2. La web compilada: se rehace solo si el código es más nuevo que la última compilación.
$dist = "$raiz\frontend\dist\index.html"
$ultimoCambio = Get-ChildItem "$raiz\frontend\src", "$raiz\frontend\index.html", "$raiz\frontend\public" -Recurse -File |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not (Test-Path $dist) -or $ultimoCambio.LastWriteTime -gt (Get-Item $dist).LastWriteTime) {
    Push-Location "$raiz\frontend"
    & npm run build *> "$logs\aleph-web-build.log"
    Pop-Location
}

# 3. El servidor, oculto. Su registro queda en logs\aleph.log.
if (-not (Responde "$url/api/health")) {
    $env:STATIC_DIR = "$raiz\frontend\dist"
    $env:FRONTEND_ORIGIN = $url
    Push-Location "$raiz\backend"
    & uv run alembic upgrade head *> "$logs\aleph-migraciones.log"
    Start-Process uv -ArgumentList "run", "uvicorn", "app.main:app", "--port", "8000" -WindowStyle Hidden `
        -RedirectStandardOutput "$logs\aleph.log" -RedirectStandardError "$logs\aleph-errores.log"
    Pop-Location
}

# 4. Esperar a que responda (como mucho 4 minutos) y abrir Chrome.
$limite = (Get-Date).AddMinutes(4)
while (-not (Responde $url)) {
    if ((Get-Date) -gt $limite) {
        Avisa "Aleph no ha podido arrancar. Mira logs\aleph-errores.log"
        exit 1
    }
    Start-Sleep -Seconds 2
}
if (-not $SinVentana) { Chrome $url }
