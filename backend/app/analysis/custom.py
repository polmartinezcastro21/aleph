"""Empresas añadidas por ti: cualquier acción del mundo, no solo las de los universos.

Se buscan en Yahoo por nombre o ticker, se descargan sus cuentas y precios en el momento y
quedan en el universo «mine» («Añadidas por mí»), que se actualiza cada día como los demás.
Para compararlas (medianas del sector, rivales) se analizan junto a todas las demás empresas.
"""

import re

import yfinance as yf
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Instrument, InstrumentType, UniverseMember

MINE = "mine"
ALL_UNIVERSES = ("es", "eu", "us", MINE)
TICKER = re.compile(r"^[A-Za-z0-9.\-^=]{1,20}$")


def lookup(query: str, limit: int = 8) -> list[dict]:
    """Acciones que coinciden con lo buscado (nombre o ticker)."""
    quotes = yf.Search(query, max_results=limit * 2).quotes or []
    out = []
    for q in quotes:
        if q.get("quoteType") != "EQUITY" or not q.get("symbol"):
            continue
        out.append({
            "ticker": q["symbol"],
            "name": q.get("longname") or q.get("shortname") or q["symbol"],
            "exchange": q.get("exchDisp") or q.get("exchange"),
        })  # fmt: skip
    return out[:limit]


def universe_of(session: Session, instrument_id: int) -> str | None:
    codes = set(
        session.scalars(
            select(UniverseMember.universe).where(UniverseMember.instrument_id == instrument_id)
        )
    )
    return next((c for c in ALL_UNIVERSES if c in codes), None)


def add_company(session: Session, ticker: str, fundamentals, prices) -> tuple[Instrument, str]:
    """Da de alta (si hace falta) y descarga cuentas y precios. Devuelve (empresa, universo)."""
    from app.fundamentals.ingestion import update_fundamentals
    from app.market_data.fx import update_fx
    from app.market_data.ingestion import update_prices

    ticker = ticker.strip().upper()
    if not TICKER.match(ticker):
        raise ValueError("Ticker no válido")
    inst = session.scalar(select(Instrument).where(Instrument.ticker == ticker))
    if inst is not None and (code := universe_of(session, inst.id)):
        return inst, code
    if inst is None:
        info = yf.Ticker(ticker).info or {}
        if info.get("quoteType") != "EQUITY":
            raise ValueError("No es una acción (o la fuente no la encuentra)")
        inst = Instrument(
            type=InstrumentType.STOCK,
            data_source="yahoo",
            ticker=ticker,
            name=info.get("longName") or info.get("shortName") or ticker,
            currency=(info.get("currency") or "EUR").upper(),
        )
        session.add(inst)
        session.flush()
    session.add(UniverseMember(universe=MINE, instrument_id=inst.id))
    session.commit()
    status, _, message = update_fundamentals(session, fundamentals, inst)
    update_prices(session, prices, inst)
    session.commit()
    # Tipo de cambio de su moneda (y de la de sus cuentas), si no lo teníamos.
    from app.models import CompanyProfile

    prof = session.get(CompanyProfile, inst.id)
    update_fx(session, {c for c in (inst.currency, prof.financial_currency if prof else None) if c})
    session.commit()
    if status == "error":
        raise ValueError(f"No se han podido descargar sus datos: {message[:150]}")
    return inst, MINE
