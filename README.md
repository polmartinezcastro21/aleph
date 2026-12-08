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

## Datos de mercado

Los precios salen de Yahoo Finance (gratis, vía `yfinance`). Cada carga pasa un control de
calidad (precios vacíos o negativos, fechas futuras, saltos y huecos sospechosos) y queda
registrada en la tabla `price_ingestions`. `iniciar.ps1` actualiza los precios al arrancar.

```powershell
cd backend
uv run python -m app.cli add IE00B03HD191              # alta por ISIN
uv run python -m app.cli add IWDA.AS --isin IE00B4L5Y983  # alta por ticker
uv run python -m app.cli update                        # actualizar todos los precios
uv run python -m app.cli list
```

## Centro de análisis

Analiza todas las empresas de la Bolsa de Madrid (Mercado Continuo, Latibex y BME Growth) con
datos de Yahoo Finance: cuentas anuales, valoración y opinión de los analistas (con una foto
diaria para ver su evolución). Todas las métricas las calcula la app con las cuentas, y cada
una indica qué datos faltan.

- **Métricas:** valoración, rentabilidad (ROIC, ROE...), crecimiento, deuda y precio.
- **Puntuaciones:** Piotroski F-score (mejora de la empresa) y Altman Z-score (riesgo de quiebra).
- **Factores:** valor, calidad, crecimiento, solvencia, momento y estabilidad, como percentil
  frente al resto de empresas. Los pesos los elige el usuario. No son recomendaciones.
- **Monedas:** las cuentas en otras monedas se convierten a euros antes de calcular ratios.

```powershell
cd backend
uv run python -m app.cli universe es                # cargar la lista de empresas
uv run python -m app.cli fundamentals es --prices   # cuentas, valoración, analistas y precios (~15 min)
uv run python -m app.cli fx                         # tipos de cambio
```

## Tests

Los tests usan una base de datos aparte (`cartera_test`) y una fuente de datos falsa, así que no
necesitan internet ni tocan los datos reales.

```powershell
cd backend
uv run pytest
uv run ruff check .
```
