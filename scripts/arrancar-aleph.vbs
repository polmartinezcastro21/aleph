' Enciende Aleph en segundo plano, sin abrir ninguna ventana (al iniciar sesión en Windows).
' Lo lanza la tarea programada «Aleph - arrancar al iniciar sesion».
Set fso = CreateObject("Scripting.FileSystemObject")
carpeta = fso.GetParentFolderName(WScript.ScriptFullName)
CreateObject("WScript.Shell").Run "powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File """ & carpeta & "\abrir-aleph.ps1"" -SinVentana", 0, False
