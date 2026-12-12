"""API de los escenarios propios (tus supuestos sobre una empresa → su valor)."""

import statistics
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.analysis import scenario, service
from app.api.deps import CurrentUser, SessionDep
from app.models import Instrument, Scenario

router = APIRouter(prefix="/api/scenarios", tags=["escenarios"])


def _analysis(session, instrument_id: int):
    universes = service.universes_of(session, instrument_id)
    if not universes:
        raise HTTPException(404, "Esta empresa no está en el análisis")
    code = "mine" if "mine" in universes else universes[0]
    analyses = service.analyze_universe(session, code)
    a = analyses.get(instrument_id)
    if a is None:
        raise HTTPException(404, "Esta empresa no está en el análisis")
    return a, analyses


def _base(a) -> dict | None:
    """Punto de partida en la moneda de la cotización: precio, ventas y acciones."""
    m = a.metrics
    price = float(a.snapshot.price) if a.snapshot and a.snapshot.price is not None else None
    mcap, ps = m.get("market_cap"), m.get("price_to_sales")
    if not price or not mcap or not ps or ps <= 0:
        return None
    return {
        "price": price,
        "currency": a.instrument.currency or "EUR",
        "revenue": mcap / ps,
        "shares": mcap / price,
        "net_margin": m.get("net_margin"),
        "period": a.financials.years[0] if a.financials.years else None,
    }


def _out(s: Scenario, base: dict | None, a) -> dict:
    price = base["price"] if base else float(s.base_price)
    r = scenario.value(float(s.base_revenue), float(s.base_shares), float(s.revenue_growth),
                       float(s.net_margin), float(s.exit_pe), price, s.years,
                       float(s.discount_rate))  # fmt: skip
    elapsed = (datetime.now(UTC) - s.created_at).days / 365.25
    # Solo se comparan las ventas cuando ya hay cuentas de un ejercicio posterior.
    newer = base and base["period"] and s.base_period and base["period"] > s.base_period
    checks = scenario.review(
        float(s.base_revenue), float(s.revenue_growth), float(s.net_margin),
        (base["period"] - s.base_period).days / 365.25 if newer else 0,
        base["revenue"] if newer else None,
        base["net_margin"] if newer else None,
    )  # fmt: skip
    return {
        "id": s.id,
        "name": s.name,
        "note": s.note,
        "revenue_growth": float(s.revenue_growth),
        "net_margin": float(s.net_margin),
        "exit_pe": float(s.exit_pe),
        "years": s.years,
        "discount_rate": float(s.discount_rate),
        "created_at": s.created_at,
        "base_price": float(s.base_price),
        "price_change": price / float(s.base_price) - 1 if s.base_price else None,
        "elapsed_years": elapsed,
        "result": r.__dict__,
        "review": checks,
    }


@router.get("")
def list_for_company(instrument_id: int, session: SessionDep, user: CurrentUser) -> dict:
    a, analyses = _analysis(session, instrument_id)
    base = _base(a)
    sector = a.profile.sector if a.profile else None
    pes = [
        x.metrics["pe"]
        for x in analyses.values()
        if x.profile and x.profile.sector == sector and x.metrics.get("pe")
    ]
    hist = (a.valuation_vs_history or {}).get("pe", {}).get("median")
    saved = session.scalars(
        select(Scenario)
        .where(Scenario.user_id == user.id, Scenario.instrument_id == instrument_id)
        .order_by(Scenario.created_at.desc())
    )
    return {
        "base": base,
        "presets": scenario.presets(
            a.metrics,
            statistics.median(pes) if len(pes) >= 3 else None,
            hist,
            a.metrics.get("revenue_growth_next"),
        ),
        "saved": [_out(s, base, a) for s in saved],
    }


class ScenarioIn(BaseModel):
    instrument_id: int
    name: str = Field(min_length=1, max_length=100)
    note: str | None = Field(default=None, max_length=2000)
    revenue_growth: float = Field(ge=-0.5, le=1)
    net_margin: float = Field(ge=-1, le=1)
    exit_pe: float = Field(gt=0, le=200)
    years: int = Field(default=scenario.DEFAULT_YEARS, ge=1, le=15)
    discount_rate: float = Field(default=scenario.DEFAULT_RATE, ge=0.01, le=0.3)


@router.post("", status_code=201)
def create(body: ScenarioIn, session: SessionDep, user: CurrentUser) -> dict:
    if session.get(Instrument, body.instrument_id) is None:
        raise HTTPException(404, "Empresa no encontrada")
    a, _ = _analysis(session, body.instrument_id)
    base = _base(a)
    if base is None:
        raise HTTPException(
            422, "Faltan el precio o las ventas de esta empresa para calcular escenarios"
        )
    s = Scenario(
        user_id=user.id, **body.model_dump(),
        base_price=base["price"], base_revenue=base["revenue"], base_shares=base["shares"],
        base_period=base["period"], currency=base["currency"],
    )  # fmt: skip
    session.add(s)
    session.commit()
    session.refresh(s)
    return _out(s, base, a)


@router.delete("/{scenario_id}", status_code=204)
def delete(scenario_id: int, session: SessionDep, user: CurrentUser) -> None:
    s = session.get(Scenario, scenario_id)
    if s is None or s.user_id != user.id:
        raise HTTPException(404, "Escenario no encontrado")
    session.delete(s)
    session.commit()
