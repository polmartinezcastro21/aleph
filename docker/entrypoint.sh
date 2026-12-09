#!/bin/sh
# Arranque del contenedor: pone la base de datos al día y lanza la API.
set -e

echo "Actualizando las tablas de la base de datos..."
alembic upgrade head

if [ "$DEMO_MODE" = "true" ]; then
    # En la demo, cada arranque deja los datos inventados como nuevos.
    python -m app.cli demo
fi

if [ "$LOAD_MARKET_DATA" = "true" ]; then
    # Datos de mercado reales (gratuitos) para Análisis, Fondos y Laboratorio.
    # Tarda un rato: se hace en segundo plano mientras la web ya funciona.
    (python -m app.cli lab && python -m app.cli funds \
        && python -m app.cli universe es && python -m app.cli fundamentals es --prices \
        || echo "Fallo al cargar datos de mercado") &
fi

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" \
    --proxy-headers --forwarded-allow-ips="*"
