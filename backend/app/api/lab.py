"""API del Laboratorio."""

from datetime import date

from fastapi import APIRouter, HTTPException, Query

from app.api.deps import SessionDep
from app.lab import experiments as ex
from app.lab import (
    fair_value_backtest,
    moat_backtest,
    scores_backtest,
    service,
    thesis_backtest,
)
from app.models import UniverseMember

router = APIRouter(prefix="/api/lab", tags=["laboratorio"])


def _series(session, index_id: int):
    if session.get(UniverseMember, (service.LAB_UNIVERSE, index_id)) is None:
        raise HTTPException(404, "Índice no encontrado en el laboratorio")
    points = service.index_series(session, index_id)
    if len(points) < 300:
        raise HTTPException(422, "Este índice tiene muy poca historia")
    return points


@router.get("/indices")
def indices(session: SessionDep) -> list[dict]:
    return service.lab_indices(session)


@router.get("/drawdown")
def drawdown(
    session: SessionDep,
    index_id: int,
    threshold: float = Query(-0.2, ge=-0.8, le=-0.05, description="caída desde máximos"),
) -> dict:
    """Después de caer un X % desde máximos, ¿qué rentabilidad hubo?"""
    key = ("drawdown", index_id, round(threshold, 3))
    return service.cached(key, lambda: ex.after_drawdown(_series(session, index_id), threshold))


@router.get("/holding")
def holding(session: SessionDep, index_id: int) -> dict:
    """Rentabilidad según cuántos años se mantiene la inversión."""
    return service.cached(
        ("holding", index_id), lambda: ex.holding_periods(_series(session, index_id))
    )


@router.get("/lump-dca")
def lump_dca(
    session: SessionDep,
    index_id: int,
    spread_months: int = Query(12, ge=2, le=60),
    horizon_years: int = Query(10, ge=3, le=30),
) -> dict:
    """¿Invertir todo de golpe o repartirlo en varios meses?"""
    key = ("lump", index_id, spread_months, horizon_years)
    return service.cached(
        key, lambda: ex.lump_vs_dca(_series(session, index_id), spread_months, horizon_years)
    )


@router.get("/seasonality")
def seasonality(session: SessionDep, index_id: int) -> dict:
    """¿Hay meses mejores que otros? ¿Funciona "vende en mayo y vete"?"""
    return service.cached(("season", index_id), lambda: ex.seasonality(_series(session, index_id)))


@router.get("/scores")
def scores(session: SessionDep, universe: str = "es") -> dict:
    """¿Las empresas con mejor puntuación en el Centro de análisis lo hicieron mejor después?"""

    def run():
        companies = service.scores_backtest_data(session, universe)
        today = date.today()
        starts = [date(y, 4, 30) for y in range(2019, today.year + 1) if date(y, 4, 30) < today]
        return scores_backtest.backtest(companies, starts, today)

    return service.cached(("scores", universe), run)


@router.get("/momentum")
def momentum(
    session: SessionDep,
    lookback: int = Query(12, ge=3, le=24),
    universe: str = "es",
    cost: float = Query(0.0, ge=0, le=0.02),
) -> dict:
    """¿Las acciones que más han subido siguen subiendo? (bolsa española)"""

    def run():
        stocks = service.monthly_closes(session, universe)
        return ex.momentum_backtest(stocks, lookback=lookback, cost=cost)

    return service.cached(("momentum", universe, lookback, cost), run)


@router.get("/fair-value")
def fair_value(session: SessionDep) -> dict:
    """¿Las empresas que salían "infravaloradas" según el valor justo lo hicieron mejor después?"""

    def run():
        companies = service.scores_backtest_data(session, ["es", "eu", "us"])
        today = date.today()
        starts = [date(y, 4, 30) for y in range(2019, today.year + 1) if date(y, 4, 30) < today]
        return fair_value_backtest.backtest(companies, starts, today)

    return service.cached(("fair_value",), run)


@router.get("/thesis")
def thesis_test(session: SessionDep) -> dict:
    """¿Las empresas con «Señales de peligro» en la Prueba de la tesis lo hicieron peor después?"""

    def run():
        companies = service.scores_backtest_data(session, ["es", "eu", "us"])
        today = date.today()
        starts = [date(y, 4, 30) for y in range(2019, today.year + 1) if date(y, 4, 30) < today]
        return thesis_backtest.backtest(companies, starts, today)

    return service.cached(("thesis",), run)


@router.get("/moat")
def moat_test(session: SessionDep) -> dict:
    """¿Las empresas con foso y las de 5 estrellas lo hicieron mejor después?"""

    def run():
        companies = service.scores_backtest_data(session, ["es", "eu", "us"])
        today = date.today()
        starts = [date(y, 4, 30) for y in range(2019, today.year + 1) if date(y, 4, 30) < today]
        return moat_backtest.backtest(companies, starts, today)

    return service.cached(("moat",), run)
