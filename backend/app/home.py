"""Inicio: «¿cómo voy?» en una respuesta.

Patrimonio neto, lo que han hecho hoy tus inversiones (y cuáles se han movido más), cómo está el
mercado y las alertas importantes sin leer.
"""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import wealth
from app.models import Alert, MacroObservation, Portfolio, PortfolioKind, User

MARKET = [
    ("ibex", "IBEX 35"),
    ("sp500", "S&P 500"),
    ("msci_world", "Mundo"),
    ("eurusd", "Euro/dólar"),
]
IMPORTANT = ("grave", "aviso")


def _today_moves(session: Session, user: User) -> tuple[float, float, list[dict]]:
    """Valor de las carteras reales, cuánto ha cambiado en la última sesión y quién lo ha movido."""
    from app.market_data.fx import latest_rates
    from app.portfolio import service

    rates = latest_rates(session)
    total = change = 0.0
    movers: dict[int, dict] = {}
    for p in session.scalars(
        select(Portfolio).where(Portfolio.user_id == user.id, Portfolio.kind == PortfolioKind.REAL)
    ):
        positions = [x for x in service.summary(session, p).positions if x.quantity > 1e-9]
        prices = service.load_prices(session, {x.instrument.id for x in positions})
        for pos in positions:
            rate = rates.get((pos.instrument.currency or "EUR").upper(), 1.0)
            value = pos.market_value * rate
            total += value
            series = prices.get(pos.instrument.id)
            last = series.last_on(date.today()) if series else None
            prev = series.last_on(date.fromordinal(last[0].toordinal() - 1)) if last else None
            if not last or not prev or not prev[1]:
                continue
            pct = last[1] / prev[1] - 1
            eur = value - value / (1 + pct)
            change += eur
            m = movers.setdefault(
                pos.instrument.id,
                {"id": pos.instrument.id, "name": pos.instrument.name,
                 "type": pos.instrument.type, "pct": pct, "eur": 0.0, "date": last[0]},
            )  # fmt: skip
            m["eur"] += eur
    top = sorted(movers.values(), key=lambda m: -abs(m["eur"]))[:4]
    return total, change, top


def _market(session: Session) -> list[dict]:
    out = []
    for key, label in MARKET:
        rows = session.execute(
            select(MacroObservation.date, MacroObservation.value)
            .where(MacroObservation.series == key)
            .order_by(MacroObservation.date.desc())
            .limit(2)
        ).all()
        if len(rows) == 2 and rows[1][1]:
            out.append({"key": key, "label": label, "value": float(rows[0][1]), "date": rows[0][0],
                        "change": float(rows[0][1] / rows[1][1] - 1)})  # fmt: skip
    return out


def status(session: Session, user: User) -> dict:
    invested, change, movers = _today_moves(session, user)
    w = wealth.overview(session, user)
    alerts = session.scalars(
        select(Alert)
        .where(Alert.user_id == user.id, Alert.read_at.is_(None), Alert.severity.in_(IMPORTANT))
        .order_by(Alert.created_at.desc())
        .limit(3)
    ).all()
    base = invested - change
    return {
        "net_worth": w["totals"]["net"],
        "has_wealth": bool(w["items"]),
        "wealth_history": w["history"][-90:],
        "investments": invested,
        "change_today": change,
        "change_today_pct": change / base if base else None,
        "movers": movers,
        "market": _market(session),
        "alerts": [
            {"id": a.id, "title": a.title, "severity": a.severity, "instrument_id": a.instrument_id}
            for a in alerts
        ],  # fmt: skip
    }
