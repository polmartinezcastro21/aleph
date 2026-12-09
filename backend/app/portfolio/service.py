"""Une los cálculos de cartera (calc.py) con la base de datos."""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Instrument, Portfolio, Price, Transaction
from app.portfolio.calc import (
    PriceSeries,
    Tx,
    annualize,
    benchmark_history,
    build_positions,
    daily_history,
    time_weighted_returns,
    xirr,
)
from app.risk import RiskView, explain, portfolio_risk


def to_tx(t: Transaction) -> Tx:
    return Tx(
        date=t.date,
        instrument_id=t.instrument_id,
        type=t.type,
        quantity=float(t.quantity),
        price=float(t.price),
        fees=float(t.fees),
        id=t.id or 0,
    )


def load_txs(session: Session, portfolio_id: int) -> list[Tx]:
    rows = session.scalars(select(Transaction).where(Transaction.portfolio_id == portfolio_id))
    return [to_tx(t) for t in rows]


def load_prices(session: Session, instrument_ids: set[int]) -> dict[int, PriceSeries]:
    if not instrument_ids:
        return {}
    points: dict[int, list[tuple[date, float]]] = {i: [] for i in instrument_ids}
    rows = session.execute(
        select(Price.instrument_id, Price.date, Price.close).where(
            Price.instrument_id.in_(instrument_ids)
        )
    )
    for inst, d, close in rows:
        points[inst].append((d, float(close)))
    return {i: PriceSeries(p) for i, p in points.items()}


def price_on(session: Session, instrument_id: int, day: date) -> Price | None:
    """Último precio publicado en `day` o antes."""
    return session.scalar(
        select(Price)
        .where(Price.instrument_id == instrument_id, Price.date <= day)
        .order_by(Price.date.desc())
        .limit(1)
    )


@dataclass
class PositionView:
    instrument: Instrument
    quantity: float
    avg_price: float | None
    cost_basis: float
    last_price: float | None
    last_price_date: date | None
    market_value: float
    unrealized_pnl: float
    unrealized_pct: float | None
    weight: float
    realized_pnl: float
    dividends: float


@dataclass
class Summary:
    as_of: date | None
    start_date: date | None
    value: float
    invested: float
    cost_basis: float
    unrealized_pnl: float
    realized_pnl: float
    dividends: float
    fees: float
    total_pnl: float
    twr: float | None
    twr_annual: float | None
    xirr: float | None
    positions: list[PositionView]
    risk: "CartRisk | None" = None


@dataclass
class CartRisk:
    view: RiskView
    weeks: int
    diversification: float
    contributions: dict[int, float]


def summary(session: Session, portfolio: Portfolio, today: date | None = None) -> Summary:
    today = today or date.today()
    txs = load_txs(session, portfolio.id)
    positions = build_positions(txs)
    prices = load_prices(session, set(positions))
    instruments = {
        i.id: i for i in session.scalars(select(Instrument).where(Instrument.id.in_(positions)))
    }
    history = daily_history(txs, prices, today)

    views = []
    for inst_id, p in positions.items():
        last = prices[inst_id].last_on(today) if prices.get(inst_id) else None
        # Si la última compra es más reciente que el último precio publicado, se usa su precio.
        last_tx = max((t for t in txs if t.instrument_id == inst_id), key=lambda t: t.date)
        if last is None or last_tx.date > last[0]:
            last = (last_tx.date, last_tx.price)
        value = p.quantity * last[1]
        unrealized = value - p.cost_basis if p.is_open else 0.0
        views.append(
            PositionView(
                instrument=instruments[inst_id],
                quantity=p.quantity,
                avg_price=p.avg_price,
                cost_basis=p.cost_basis,
                last_price=last[1],
                last_price_date=last[0],
                market_value=value,
                unrealized_pnl=unrealized,
                unrealized_pct=unrealized / p.cost_basis if p.cost_basis > 0 else None,
                weight=0.0,
                realized_pnl=p.realized_pnl,
                dividends=p.dividends,
            )
        )
    total_value = sum(v.market_value for v in views)
    for v in views:
        v.weight = v.market_value / total_value if total_value > 0 else 0.0
    views.sort(key=lambda v: (-v.market_value, v.instrument.name))

    invested = -sum(t.cash_flow for t in txs)
    twr = time_weighted_returns(history)[-1] if history else None
    start = history[0].date if history else None
    flows = [(t.date, t.cash_flow) for t in txs] + [(today, total_value)]
    risk = None
    weights = {v.instrument.id: v.weight for v in views if v.market_value > 0}
    series = {
        i: list(zip(prices[i].dates, prices[i].closes, strict=True))
        for i in weights
        if prices.get(i)
    }
    pr = portfolio_risk(weights, series, today)
    if pr and (view := explain(pr.volatility)):
        risk = CartRisk(view, pr.weeks, pr.diversification, pr.contributions)
    return Summary(
        as_of=today if txs else None,
        start_date=start,
        value=total_value,
        invested=invested,
        cost_basis=sum(p.cost_basis for p in positions.values()),
        unrealized_pnl=sum(v.unrealized_pnl for v in views),
        realized_pnl=sum(p.realized_pnl for p in positions.values()),
        dividends=sum(p.dividends for p in positions.values()),
        fees=sum(p.fees for p in positions.values()),
        total_pnl=total_value - invested,
        twr=twr,
        twr_annual=annualize(twr, start, today) if twr is not None and start else None,
        xirr=xirr(flows) if txs else None,
        positions=views,
        risk=risk,
    )


@dataclass
class HistoryPoint:
    date: date
    value: float
    invested: float
    twr: float
    benchmark_value: float | None


def history(
    session: Session, portfolio: Portfolio, benchmark_id: int | None, today: date | None = None
) -> list[HistoryPoint]:
    today = today or date.today()
    txs = load_txs(session, portfolio.id)
    ids = {t.instrument_id for t in txs}
    prices = load_prices(session, ids | ({benchmark_id} if benchmark_id else set()))
    hist = daily_history(txs, {i: prices[i] for i in ids}, today)
    twr = time_weighted_returns(hist)
    bench = (
        benchmark_history(hist, prices[benchmark_id])
        if benchmark_id and prices.get(benchmark_id)
        else [None] * len(hist)
    )
    return [
        HistoryPoint(h.date, h.value, h.invested, r, b)
        for h, r, b in zip(hist, twr, bench, strict=True)
    ]
