"""Carga de datos para el laboratorio y caché de los experimentos pesados."""

import time
from collections import defaultdict
from datetime import date

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.lab.catalog import LAB_INDICES
from app.market_data.ingestion import InstrumentAlreadyExists, add_instrument, update_prices
from app.market_data.provider import PriceProvider
from app.models import Instrument, Price, UniverseMember

LAB_UNIVERSE = "lab"


def load_lab_indices(session: Session, provider: PriceProvider, progress=print) -> None:
    """Da de alta los índices del laboratorio y descarga toda su historia."""
    for idx in LAB_INDICES:
        inst = session.scalar(
            select(Instrument).where(
                Instrument.data_source == provider.name, Instrument.ticker == idx.ticker
            )
        )
        if inst is None:
            try:
                inst = add_instrument(session, provider, idx.ticker)
            except InstrumentAlreadyExists:
                continue
        # El catálogo manda: la fuente no siempre da bien el nombre o la moneda de un índice.
        inst.name, inst.currency = idx.name, idx.currency
        if session.get(UniverseMember, (LAB_UNIVERSE, inst.id)) is None:
            session.add(UniverseMember(universe=LAB_UNIVERSE, instrument_id=inst.id))
        result = update_prices(session, provider, inst)
        session.commit()
        progress(f"{idx.ticker:<18} {result.rows_saved:>6} precios  {idx.name}")


def lab_indices(session: Session) -> list[dict]:
    notes = {i.ticker: i for i in LAB_INDICES}
    rows = session.execute(
        text(
            """
            select i.id, i.ticker, i.name, i.currency, min(p.date), max(p.date)
            from instruments i
            join universe_members u on u.instrument_id = i.id and u.universe = :u
            join prices p on p.instrument_id = i.id
            group by i.id
            order by min(p.date)
            """
        ),
        {"u": LAB_UNIVERSE},
    ).all()
    out = []
    for id_, ticker, name, currency, first, last in rows:
        meta = notes.get(ticker)
        out.append(
            {
                "id": id_,
                "ticker": ticker,
                "name": name,
                "currency": currency,
                "first": first,
                "last": last,
                "years": round((last - first).days / 365.25, 1),
                "with_dividends": meta.with_dividends if meta else None,
                "note": meta.note if meta else None,
            }
        )
    return out


def index_series(session: Session, instrument_id: int) -> list[tuple[date, float]]:
    rows = session.execute(
        select(Price.date, Price.close)
        .where(Price.instrument_id == instrument_id)
        .order_by(Price.date)
    )
    return [(d, float(p)) for d, p in rows]


def monthly_closes(session: Session, universe: str) -> dict[int, list[tuple[date, float]]]:
    """Último precio de cada mes de cada acción del universo, calculado en la base de datos.

    DISTINCT ON se queda con una fila por (acción, mes): la de fecha más alta. Así se traen
    unas decenas de miles de filas en lugar de más de un millón.
    """
    rows = session.execute(
        text(
            """
            select distinct on (p.instrument_id, date_trunc('month', p.date))
                   p.instrument_id, p.date, coalesce(p.adj_close, p.close)
            from prices p
            join universe_members u on u.instrument_id = p.instrument_id and u.universe = :u
            order by p.instrument_id, date_trunc('month', p.date), p.date desc
            """
        ),
        {"u": universe},
    )
    out: dict[int, list[tuple[date, float]]] = defaultdict(list)
    for inst, d, p in rows:
        out[inst].append((d, float(p)))
    return out


def scores_backtest_data(session: Session, universe: str | list[str] = "es"):
    """Datos para probar las puntuaciones: cuentas (solo empresas que presentan en la moneda en
    la que cotizan, para no mezclar tipos de cambio) y precios ajustados diarios desde 2017."""
    from app.analysis.service import _financials
    from app.lab.experiments import Prices
    from app.lab.scores_backtest import Company
    from app.models import CompanyProfile

    universes = [universe] if isinstance(universe, str) else universe
    rows = session.execute(
        select(
            Instrument.id, CompanyProfile.sector, CompanyProfile.financial_currency,
            Instrument.currency,
        )
        .join(UniverseMember, UniverseMember.instrument_id == Instrument.id)
        .join(CompanyProfile, CompanyProfile.instrument_id == Instrument.id)
        .where(UniverseMember.universe.in_(universes))
        .distinct()
    ).all()  # fmt: skip
    ids = [i for i, _, cur, quote in rows if (cur or "EUR") == (quote or "EUR").upper()]
    sectors = {i: s for i, s, _, _ in rows}
    fins = _financials(session, ids)
    prices: dict[int, list[tuple[date, float]]] = defaultdict(list)
    for inst, d, p in session.execute(
        text(
            "select instrument_id, date, coalesce(adj_close, close) from prices "
            "where instrument_id = any(:ids) and date >= '2017-01-01' order by instrument_id, date"
        ),
        {"ids": ids},
    ):
        prices[inst].append((d, float(p)))
    return {
        i: Company(fins[i], sectors.get(i), Prices(prices[i]))
        for i in ids
        if prices.get(i) and fins[i].years
    }


_cache: dict[tuple, tuple[float, object]] = {}
CACHE_SECONDS = 3600


def cached(key: tuple, compute):
    """Los experimentos no cambian hasta que hay precios nuevos: se guardan una hora."""
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < CACHE_SECONDS:
        return hit[1]
    value = compute()
    _cache[key] = (time.monotonic(), value)
    return value
