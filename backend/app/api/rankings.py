"""API de rankings y del comparador de inversiones (acciones, ETFs y fondos)."""

from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app import rankings
from app.api.deps import SessionDep
from app.funds.service import _normalized, load_series

router = APIRouter(prefix="/api/rankings", tags=["rankings"])


@router.get("")
def list_assets(session: SessionDep) -> list[dict]:
    """Todas las inversiones con cifras comparables (el orden se elige en la app)."""
    return rankings.cached_assets(session)


@router.get("/history")
def history(session: SessionDep, ids: Annotated[list[int], Query()], years: int = 3) -> dict:
    """Cuánto valdrían 100 € invertidos hace `years` años en cada una (para el comparador)."""
    if not 1 <= len(ids) <= 4:
        raise HTTPException(422, "Elige entre 1 y 4 inversiones")
    since = date.today() - timedelta(days=round(min(max(years, 1), 10) * 365.25))
    series = load_series(session, ids)
    return {str(i): _normalized(series.get(i, []), since) for i in ids}
