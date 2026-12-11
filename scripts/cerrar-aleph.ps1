# Cierra Aleph (el servidor oculto del puerto 8000). La base de datos se queda encendida: no molesta.
$conexion = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
if (-not $conexion) { Write-Host "Aleph no estaba abierto."; exit }
foreach ($id in $conexion.OwningProcess | Sort-Object -Unique) {
    # uvicorn arranca un proceso hijo: se cierran los dos.
    Get-CimInstance Win32_Process -Filter "ParentProcessId = $id" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
    Stop-Process -Id $id -Force
}
Write-Host "Aleph cerrado."
