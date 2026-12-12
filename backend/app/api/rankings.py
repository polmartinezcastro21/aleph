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


PERIODS = {"1d": 1, "1w": 7, "1m": 30, "ytd": None, "1y": 365}


@router.get("/heatmap")
def heatmap(session: SessionDep, universe: str = "es") -> list[dict]:
    """Mapa de calor: cada empresa con su tamaño (en euros) y lo que ha cambiado su precio."""
    from app.analysis.service import analyze_universe
    from app.market_data.fx import latest_rates

    analyses = analyze_universe(session, universe)
    today = date.today()
    series = rankings.recent_series(session, list(analyses), today)
    rates = latest_rates(session)
    out = []
    for iid, a in analyses.items():
        points = [p for p in series.get(iid, []) if p[0] >= today - timedelta(days=400)]
        mcap = a.metrics.get("market_cap")
        if len(points) < 2 or not mcap or mcap <= 0:
            continue
        last_day, last = points[-1]
        if (today - last_day).days > 10:  # sin precio reciente
            continue

        def change(days: int | None, pts=points, last=last, last_day=last_day) -> float | None:
            if days == 1:  # la sesión anterior, sea cuando sea
                return last / pts[-2][1] - 1
            target = date(last_day.year, 1, 1) if days is None else last_day - timedelta(days=days)
            before = [p for d, p in pts if d <= target]
            return last / before[-1] - 1 if before else None

        rate = rates.get((a.instrument.currency or "EUR").upper(), 1.0)
        out.append({
            "id": iid, "name": a.instrument.name, "ticker": a.instrument.ticker,
            "sector": a.profile.sector if a.profile else None,
            "market_cap_eur": mcap * rate, "date": last_day,
            "changes": {k: change(v) for k, v in PERIODS.items()},
        })  # fmt: skip
    return out
