"""Calendario: próximos resultados y dividendos, y cuánto cobrarás en dividendos.

Las fechas salen de la foto diaria de cada empresa (market_snapshots). La previsión de
dividendos usa lo que tienes hoy en tus carteras reales y el dividendo anual que da la fuente:
es una estimación (las empresas pueden subirlo, bajarlo o quitarlo).
"""

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.alerts.engine import watched_ids
from app.models import Instrument, InstrumentType, MarketSnapshot, Portfolio, PortfolioKind, User
from app.portfolio.service import summary


def _latest_snapshots(session: Session) -> dict[int, MarketSnapshot]:
    last = (
        select(MarketSnapshot.instrument_id, func.max(MarketSnapshot.date).label("d"))
        .group_by(MarketSnapshot.instrument_id)
        .subquery()
    )
    rows = session.scalars(
        select(MarketSnapshot).join(
            last,
            (MarketSnapshot.instrument_id == last.c.instrument_id)
            & (MarketSnapshot.date == last.c.d),
        )
    )
    return {s.instrument_id: s for s in rows}


def holdings(session: Session, user: User) -> dict[int, float]:
    """Participaciones que tienes hoy de cada valor, sumando tus carteras reales."""
    out: dict[int, float] = {}
    for p in session.scalars(
        select(Portfolio).where(Portfolio.user_id == user.id, Portfolio.kind == PortfolioKind.REAL)
    ):
        for pos in summary(session, p).positions:
            if pos.quantity > 0:
                out[pos.instrument.id] = out.get(pos.instrument.id, 0.0) + pos.quantity
    return out


def calendar(session: Session, user: User, today: date | None = None, days: int = 60) -> dict:
    today = today or date.today()
    until = today + timedelta(days=days)
    mine = watched_ids(session, user)
    held = holdings(session, user)
    snaps = _latest_snapshots(session)
    instruments = {
        i.id: i
        for i in session.scalars(
            select(Instrument).where(
                Instrument.id.in_(list(snaps)), Instrument.type == InstrumentType.STOCK
            )
        )
    }

    events = []
    for iid, s in snaps.items():
        inst = instruments.get(iid)
        if inst is None:
            continue
        for kind, day in (("resultados", s.next_earnings), ("dividendo", s.ex_dividend_date)):
            if day and today - timedelta(days=3) <= day <= until:
                events.append({
                    "date": day, "kind": kind, "instrument_id": iid, "name": inst.name,
                    "ticker": inst.ticker, "mine": iid in mine, "held": iid in held,
                })  # fmt: skip
    events.sort(key=lambda e: (e["date"], not e["mine"], e["name"]))

    # Previsión de dividendos de lo que tienes.
    income = []
    for iid, qty in held.items():
        s = snaps.get(iid)
        inst = session.get(Instrument, iid)
        if s is None or inst is None or not s.dividend_rate:
            continue
        rate = float(s.dividend_rate)
        income.append({
            "instrument_id": iid, "name": inst.name, "ticker": inst.ticker,
            "currency": inst.currency or "EUR", "quantity": qty, "per_share": rate,
            "annual": rate * qty, "ex_dividend_date": s.ex_dividend_date,
        })  # fmt: skip
    income.sort(key=lambda r: -r["annual"])
    return {
        "events": events,
        "dividends": income,
        "annual_total_eur": sum(r["annual"] for r in income if r["currency"] == "EUR"),
    }
