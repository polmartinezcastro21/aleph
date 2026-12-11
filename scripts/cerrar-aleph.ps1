# Cierra Aleph (el servidor oculto del puerto 8000). La base de datos se queda encendida: no molesta.
# Lo ejecuta el acceso directo «Cerrar Aleph» del escritorio (a través de cerrar-aleph.vbs).
function Avisa($texto) { & "$PSScriptRoot\notificar.ps1" -Titulo "Aleph" -Texto $texto }

$conexion = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
if (-not $conexion) { Avisa "Aleph no estaba abierto."; exit }
foreach ($id in $conexion.OwningProcess | Sort-Object -Unique) {
    # uvicorn arranca procesos hijos: se cierran todos.
    Get-CimInstance Win32_Process -Filter "ParentProcessId = $id" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Stop-Process -Id $id -Force -ErrorAction SilentlyContinue
}
Avisa "Aleph cerrado. Para volver a abrirlo, usa el acceso directo «Aleph»."
