# Cartera

App personal para seguir inversiones (fondos indexados, ETFs y acciones) y analizar el mercado con datos.
La app reúne y ordena la información; las decisiones de inversión las toma el usuario.

## Tecnología

| Parte | Herramientas |
|---|---|
| Backend (API y datos) | Python 3.12, FastAPI, SQLAlchemy, Alembic |
| Base de datos | PostgreSQL 18 |
| Frontend | React + TypeScript (Vite) |

## Estructura

```
cartera/
├── backend/          API y lógica de datos
│   ├── app/          código (main.py = entrada de la API)
│   ├── migrations/   historial de cambios de la base de datos (Alembic)
│   └── tests/        tests automáticos (pytest)
├── frontend/         interfaz web (React)
├── scripts/          arrancar y parar todo
└── .env              configuración local y contraseñas (no se comparte)
```

## Arrancar

```powershell
.\scripts\iniciar.ps1
```

Luego abre http://localhost:5173. La documentación interactiva de la API está en http://localhost:8000/docs.

## Tests

```powershell
cd backend
uv run pytest
uv run ruff check .
```
