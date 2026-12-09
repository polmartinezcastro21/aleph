# Se asegura de que Ollama (la IA local) está en marcha.
# Normalmente ya lo está: el Ollama instalado arranca solo con Windows. Si no, lo arranca.

$candidatos = @(
    "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe",  # instalación normal
    "$env:USERPROFILE\herramientas\ollama\ollama.exe"    # copia portable (si existe)
)
$exe = $candidatos | Where-Object { Test-Path $_ } | Select-Object -First 1

function Test-Ollama {
    try { Invoke-RestMethod "http://127.0.0.1:11434/api/tags" -TimeoutSec 2 | Out-Null; return $true }
    catch { return $false }
}

if (Test-Ollama) {
    Write-Host "Ollama ya estaba en marcha"
    return
}
if (-not $exe) {
    Write-Host "No se encuentra Ollama: las noticias se guardarán sin analizar"
    return
}

$env:OLLAMA_HOST = "127.0.0.1:11434"  # solo accesible desde este ordenador
Start-Process -FilePath $exe -ArgumentList "serve" -WindowStyle Hidden

for ($i = 0; $i -lt 30; $i++) {
    if (Test-Ollama) { Write-Host "Ollama en marcha"; return }
    Start-Sleep -Seconds 1
}
Write-Host "Ollama no ha arrancado"
