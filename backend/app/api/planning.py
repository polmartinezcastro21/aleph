"""API de planificación: reparto objetivo, aportaciones y simulador."""

import math
import statistics
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, select

from app.api.deps import CurrentUser, SessionDep
from app.api.portfolios import _get_portfolio
from app.lab import service as lab_service
from app.lab.catalog import LAB_INDICES
from app.models import Instrument, TargetAllocation
from app.planning.models import MODELS, model_history
from app.planning.rebalance import Holding, drift, plan_contribution
from app.planning.simulate import Plan, monthly_returns, simulate
from app.portfolio import service as portfolio_service
from app.portfolio.calc import daily_history
from app.risk import explain, portfolio_risk

router = APIRouter(prefix="/api", tags=["planificación"])


class TargetIn(BaseModel):
    instrument_id: int
    percent: Decimal = Field(gt=0, le=100)


class ContributionIn(BaseModel):
    amount: float = Field(ge=0, le=10_000_000)
    allow_sells: bool = False


class SimulationIn(BaseModel):
    index_id: int
    initial: float = Field(0, ge=0, le=100_000_000)
    monthly: float = Field(300, ge=0, le=1_000_000)
    years: int = Field(20, ge=1, le=60)
    annual_increase: float = Field(0, ge=0, le=0.2)
    equity_share: float = Field(1, ge=0, le=1)
    bond_return: float = Field(0.025, ge=-0.05, le=0.15)
    bond_volatility: float = Field(0.05, ge=0, le=0.3)
    costs: float = Field(0.002, ge=0, le=0.05)
    inflation: float = Field(0.02, ge=0, le=0.2)
    goal: float | None = Field(None, ge=0)


def _plan_state(session, portfolio) -> dict:
    summary = portfolio_service.summary(session, portfolio)
    values = {p.instrument.id: p.market_value for p in summary.positions if p.quantity > 0}
    names = {p.instrument.id: p.instrument.name for p in summary.positions}
    targets = {
        t.instrument_id: float(t.percent) / 100
        for t in session.scalars(
            select(TargetAllocation).where(TargetAllocation.portfolio_id == portfolio.id)
        )
    }
    ids = set(values) | set(targets)
    for inst in session.scalars(select(Instrument).where(Instrument.id.in_(ids))):
        names.setdefault(inst.id, inst.name)
    holdings = [Holding(i, values.get(i, 0.0), targets.get(i, 0.0)) for i in ids]
    d = drift(holdings)
    total = sum(values.values())
    rows = sorted(
        (
            {
                "instrument_id": h.instrument_id,
                "name": names.get(h.instrument_id, "?"),
                "value": h.value,
                "weight": h.value / total if total else 0.0,
                "target": h.target,
                "drift": d[h.instrument_id],
            }
            for h in holdings
        ),
        key=lambda r: -r["target"],
    )
    return {
        "total": total,
        # Riesgo de la cartera tal como está y con el reparto objetivo (para comparar).
        "risk_now": _risk(session, values),
        "risk_target": _risk(session, targets),
        "target_sum": sum(targets.values()),
        "max_drift": max((abs(x) for x in d.values()), default=0.0),
        "rows": rows,
        "holdings": holdings,
        "names": names,
    }


def _risk(session, weights: dict[int, float]) -> dict | None:
    prices = portfolio_service.load_prices(session, {i for i, w in weights.items() if w > 0})
    series = {i: list(zip(p.dates, p.closes, strict=True)) for i, p in prices.items() if p}
    pr = portfolio_risk(weights, series, date.today())
    view = explain(pr.volatility) if pr else None
    if not view:
        return None
    return {
        "volatility": view.volatility,
        "risk_class": view.risk_class,
        "word": view.word,
        "sentence": view.sentence,
    }


@router.get("/portfolios/{portfolio_id}/plan")
def get_plan(portfolio_id: int, session: SessionDep, user: CurrentUser) -> dict:
    state = _plan_state(session, _get_portfolio(session, user, portfolio_id))
    return {k: v for k, v in state.items() if k not in ("holdings", "names")}


@router.put("/portfolios/{portfolio_id}/targets")
def set_targets(
    portfolio_id: int, body: list[TargetIn], session: SessionDep, user: CurrentUser
) -> dict:
    portfolio = _get_portfolio(session, user, portfolio_id)
    total = sum(t.percent for t in body)
    if total > Decimal("100.01"):
        raise HTTPException(422, f"El reparto suma {total} %: no puede pasar del 100 %")
    if len({t.instrument_id for t in body}) != len(body):
        raise HTTPException(422, "Hay instrumentos repetidos")
    found = set(
        session.scalars(
            select(Instrument.id).where(Instrument.id.in_([t.instrument_id for t in body]))
        )
    )
    if len(found) != len(body):
        raise HTTPException(404, "Algún instrumento no existe")
    session.execute(delete(TargetAllocation).where(TargetAllocation.portfolio_id == portfolio.id))
    session.add_all(
        TargetAllocation(
            portfolio_id=portfolio.id, instrument_id=t.instrument_id, percent=t.percent
        )
        for t in body
    )
    session.commit()
    return get_plan(portfolio_id, session, user)


@router.post("/portfolios/{portfolio_id}/contribution")
def contribution(
    portfolio_id: int, body: ContributionIn, session: SessionDep, user: CurrentUser
) -> dict:
    """Cuánto comprar de cada instrumento con una aportación nueva."""
    state = _plan_state(session, _get_portfolio(session, user, portfolio_id))
    if abs(state["target_sum"] - 1) > 0.001:
        raise HTTPException(422, "Primero define un reparto objetivo que sume 100 %")
    # Lo que se tiene pero no está en el objetivo (peso 0) también cuenta en el total.
    try:
        moves = plan_contribution(state["holdings"], body.amount, body.allow_sells)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return {
        "amount": body.amount,
        "moves": [
            {
                "instrument_id": m.instrument_id,
                "name": state["names"].get(m.instrument_id, "?"),
                "amount": m.amount,
                "weight_before": m.weight_before,
                "weight_after": m.weight_after,
                "target": m.target,
            }
            for m in sorted(moves, key=lambda m: -m.amount)
        ],
    }


@router.get("/planning/sources")
def sources(session: SessionDep) -> list[dict]:
    """Índices que se pueden usar como "historia" de la parte de bolsa del simulador."""
    meta = {i.ticker: i for i in LAB_INDICES}
    out = []
    for idx in lab_service.lab_indices(session):
        rets = monthly_returns(lab_service.index_series(session, idx["id"]))
        if len(rets) < 36:
            continue
        out.append(
            {
                "id": idx["id"],
                "name": idx["name"],
                "currency": idx["currency"],
                "years": idx["years"],
                "with_dividends": meta[idx["ticker"]].with_dividends
                if idx["ticker"] in meta
                else None,
                # Rentabilidad compuesta (geométrica): la media simple de los meses la exagera.
                "annual_return": math.prod(1 + r for r in rets) ** (12 / len(rets)) - 1,
                "annual_volatility": statistics.pstdev(rets) * 12**0.5,
            }
        )
    return out


@router.post("/planning/simulate")
def run_simulation(body: SimulationIn, session: SessionDep) -> dict:
    points = lab_service.index_series(session, body.index_id)
    rets = monthly_returns(points)
    if len(rets) < 36:
        raise HTTPException(422, "Ese índice no tiene historia suficiente")
    plan = Plan(**body.model_dump(exclude={"index_id"}), paths=3000)
    r = simulate(rets, plan)
    return {
        "years": r.years,
        "contributed": r.contributed,
        "percentiles": r.percentiles,
        "percentiles_real": r.percentiles_real,
        "prob_goal": r.prob_goal,
        "prob_loss": r.prob_loss,
        "median_worst_drawdown": r.median_worst_drawdown,
        "history_months": len(rets),
        "history_from": points[0][0] if points else None,
    }


@router.get("/portfolios/{portfolio_id}/models")
def compare_models(portfolio_id: int, session: SessionDep, user: CurrentUser) -> dict:
    """Tu cartera frente a carteras modelo, con el mismo dinero y las mismas fechas."""
    portfolio = _get_portfolio(session, user, portfolio_id)
    today = date.today()
    txs = portfolio_service.load_txs(session, portfolio.id)
    ids = {t.instrument_id for t in txs}
    isins = {isin for m in MODELS for isin in m.weights}
    by_isin = {
        i.isin: i for i in session.scalars(select(Instrument).where(Instrument.isin.in_(isins)))
    }
    model_ids = {i.id for i in by_isin.values()}
    prices = portfolio_service.load_prices(session, ids | model_ids)
    history = daily_history(txs, {i: prices[i] for i in ids if i in prices}, today)
    if not history:
        return {"dates": [], "portfolio": [], "models": []}
    step = max(1, len(history) // 200)  # como mucho ~200 puntos para el gráfico
    keep = list(range(0, len(history), step))
    if keep[-1] != len(history) - 1:
        keep.append(len(history) - 1)
    series = {isin: prices[i.id] for isin, i in by_isin.items() if prices.get(i.id)}
    out = []
    for m in MODELS:
        values = model_history(history, m.weights, series)
        risk = None
        if values is not None:
            pr = portfolio_risk(
                {by_isin[k].id: w for k, w in m.weights.items()},
                {
                    by_isin[k].id: list(zip(series[k].dates, series[k].closes, strict=True))
                    for k in m.weights
                },
                today,
            )
            risk = pr.volatility if pr else None
        out.append(
            {
                "key": m.key,
                "name": m.name,
                "description": m.description,
                "available": values is not None,
                "value": values[-1] if values else None,
                "difference": values[-1] - history[-1].value if values and values[-1] else None,
                "volatility": risk,
                "history": [values[i] for i in keep] if values else [],
            }
        )
    return {
        "dates": [history[i].date for i in keep],
        "portfolio": [history[i].value for i in keep],
        "invested": history[-1].invested,
        "value": history[-1].value,
        "models": out,
    }
