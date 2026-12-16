"""Punto de entrada de la API."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import live
from app.api import (
    alerts,
    analysis,
    assistant,
    auth,
    bank,
    calendar,
    expenses,
    exports,
    funds,
    goals,
    home,
    imports,
    instruments,
    lab,
    macro,
    news,
    notify,
    planning,
    portfolios,
    rankings,
    reports,
    scenarios,
    screens,
    strategies,
    tax,
    wealth,
)
from app.api.deps import get_current_user
from app.config import settings
from app.db import get_session


@asynccontextmanager
async def lifespan(_app: FastAPI):
    live.start()  # noticias y datos al día mientras la app está abierta
    yield


app = FastAPI(title="Aleph API", version="2.6.0", lifespan=lifespan)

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
app.include_router(bank.public)  # vuelta desde la web del banco
protected = [Depends(get_current_user)]
ROUTERS = (
    instruments, portfolios, imports, analysis, funds, lab, news, alerts, reports, planning, tax,
    expenses, goals, assistant, exports, bank, rankings, calendar, macro, scenarios, screens,
    notify, wealth, home,
    strategies,
)  # fmt: skip
for module in ROUTERS:
    app.include_router(module.router, dependencies=protected)


@app.get("/api/live", dependencies=protected)
def live_status() -> dict:
    """Cuándo fue la última revisión de noticias y qué se puso al día."""
    s = live.status
    return {
        "enabled": settings.live_update_minutes > 0 and not settings.demo_mode,
        "running": s.running,
        "last_run": s.last_run,
        "next_run": s.next_run,
        "checked": s.checked,
        "new_news": s.new_news,
        "refreshed": s.refreshed,
    }


@app.get("/api/health")
def health(session: Annotated[Session, Depends(get_session)]) -> dict:
    """Comprueba que la API y la base de datos responden."""
    db_version = session.execute(text("select version()")).scalar_one()
    return {"status": "ok", "database": db_version.split(",")[0]}


# En Docker (o publicada) la propia API sirve la web ya compilada: todo en un solo servidor.
# En desarrollo no hace falta: el frontend lo sirve Vite.
if settings.static_dir and Path(settings.static_dir).is_dir():
    app.mount("/", StaticFiles(directory=settings.static_dir, html=True), name="web")
