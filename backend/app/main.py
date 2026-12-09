"""Punto de entrada de la API."""

from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api import (
    alerts,
    analysis,
    auth,
    expenses,
    funds,
    imports,
    instruments,
    lab,
    news,
    planning,
    portfolios,
    reports,
    tax,
)
from app.api.deps import get_current_user
from app.config import settings
from app.db import get_session

app = FastAPI(title="Cartera API", version="1.1.0")

# Permite que el frontend (otro puerto) llame a la API, con cookies.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Sin sesión iniciada solo responden el inicio de sesión y la comprobación de estado.
app.include_router(auth.router)
protected = [Depends(get_current_user)]
ROUTERS = (
    instruments, portfolios, imports, analysis, funds, lab, news, alerts, reports, planning, tax,
    expenses,
)  # fmt: skip
for module in ROUTERS:
    app.include_router(module.router, dependencies=protected)


@app.get("/api/health")
def health(session: Annotated[Session, Depends(get_session)]) -> dict:
    """Comprueba que la API y la base de datos responden."""
    db_version = session.execute(text("select version()")).scalar_one()
    return {"status": "ok", "database": db_version.split(",")[0]}
