# Muestra una notificación de Windows (la esquina inferior derecha).
# Uso: .\scripts\notificar.ps1 -Titulo "Cartera" -Texto "3 alertas nuevas"
param(
    [string]$Titulo = "Cartera",
    [string]$Texto = ""
)

try {
    # Las notificaciones son parte de Windows 10: no hace falta instalar nada.
    [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
    $plantilla = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent(
        [Windows.UI.Notifications.ToastTemplateType]::ToastText02)
    $textos = $plantilla.GetElementsByTagName("text")
    $textos.Item(0).AppendChild($plantilla.CreateTextNode($Titulo)) | Out-Null
    $textos.Item(1).AppendChild($plantilla.CreateTextNode($Texto)) | Out-Null
    # Se muestra "en nombre de" PowerShell, que Windows ya conoce.
    $app = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
    [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show(
        [Windows.UI.Notifications.ToastNotification]::new($plantilla))
}
catch {
    Write-Host "No se ha podido mostrar la notificación: $_"
}
