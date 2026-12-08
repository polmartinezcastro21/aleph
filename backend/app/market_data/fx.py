"""Tipos de cambio a euros (Yahoo Finance: pares como "USDEUR=X")."""

import math
from datetime import date, timedelta

import yfinance as yf
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import FxRate


def download_rates(currency: str, start: date | None) -> list[tuple[date, float]]:
    t = yf.Ticker(f"{currency}EUR=X")
    df = t.history(period="max") if start is None else t.history(start=start.isoformat())
    return [
        (ts.date(), float(row["Close"]))
        for ts, row in df.iterrows()
        if not math.isnan(float(row["Close"])) and float(row["Close"]) > 0
    ]


def update_fx(session: Session, currencies: set[str], download=download_rates) -> dict[str, int]:
    """Descarga (de forma incremental) los cambios de cada moneda a euros."""
    saved = {}
    for cur in sorted(c for c in currencies if c and c != "EUR"):
        last = session.scalar(select(func.max(FxRate.date)).where(FxRate.currency == cur))
        rows = download(cur, last - timedelta(days=7) if last else None)
        if rows:
            stmt = insert(FxRate).values(
                [{"currency": cur, "date": d, "eur_per_unit": r} for d, r in rows]
            )
            session.execute(
                stmt.on_conflict_do_update(
                    index_elements=[FxRate.currency, FxRate.date],
                    set_={"eur_per_unit": stmt.excluded.eur_per_unit},
                )
            )
        saved[cur] = len(rows)
    session.commit()
    return saved


def latest_rates(session: Session) -> dict[str, float]:
    """Último cambio conocido de cada moneda (EUR = 1)."""
    last = (
        select(FxRate.currency, func.max(FxRate.date).label("d"))
        .group_by(FxRate.currency)
        .subquery()
    )
    rows = session.execute(
        select(FxRate.currency, FxRate.eur_per_unit).join(
            last, (FxRate.currency == last.c.currency) & (FxRate.date == last.c.d)
        )
    )
    return {"EUR": 1.0} | {cur: float(rate) for cur, rate in rows}
