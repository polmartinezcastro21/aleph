# Para la base de datos PostgreSQL (el backend y el frontend se cierran cerrando sus ventanas).
& "$env:USERPROFILE\herramientas\postgresql\bin\pg_ctl.exe" -D "$env:USERPROFILE\herramientas\pgdata" stop
