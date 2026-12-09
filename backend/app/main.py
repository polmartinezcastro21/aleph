"""Punto de entrada de la API."""

from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api import (
    alerts,
    analysis,
    funds,
    instruments,
    lab,
    news,
    planning,
    portfolios,
    reports,
)
from app.config import settings
from app.db import get_session

app = FastAPI(title="Cartera API", version="0.1.0")

# Permite que el frontend (otro puerto) llame a la API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(instruments.router)
app.include_router(portfolios.router)
app.include_router(analysis.router)
app.include_router(funds.router)
app.include_router(lab.router)
app.include_router(news.router)
app.include_router(alerts.router)
app.include_router(reports.router)
app.include_router(planning.router)


@app.get("/api/health")
def health(session: Annotated[Session, Depends(get_session)]) -> dict:
    """Comprueba que la API y la base de datos responden."""
    db_version = session.execute(text("select version()")).scalar_one()
    return {"status": "ok", "database": db_version.split(",")[0]}
