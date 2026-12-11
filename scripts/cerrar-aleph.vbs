' Lanza cerrar-aleph.ps1 sin que se vea ninguna ventana (lo usa el acceso directo del escritorio).
Set fso = CreateObject("Scripting.FileSystemObject")
carpeta = fso.GetParentFolderName(WScript.ScriptFullName)
CreateObject("WScript.Shell").Run "powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File """ & carpeta & "\cerrar-aleph.ps1""", 0, False
