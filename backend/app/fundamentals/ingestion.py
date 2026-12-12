"""Carga del universo de empresas y de sus datos fundamentales en la base de datos."""

import time
from dataclasses import asdict
from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.fundamentals import insiders
from app.fundamentals.provider import FundamentalsProvider
from app.market_data.fx import update_fx
from app.market_data.provider import PriceProvider
from app.models import (
    AnalystEstimate,
    CompanyProfile,
    FinancialItem,
    IngestionStatus,
    Instrument,
    InstrumentType,
    MarketSnapshot,
    PriceIngestion,
    UniverseMember,
)


def load_universe(session: Session, provider: FundamentalsProvider, code: str) -> tuple[int, int]:
    """Da de alta las empresas del universo que falten. Devuelve (nuevas, total)."""
    entries = provider.universe(code)
    existing = {
        i.ticker: i
        for i in session.scalars(select(Instrument).where(Instrument.data_source == provider.name))
    }
    members = set(
        session.scalars(select(UniverseMember.instrument_id).where(UniverseMember.universe == code))
    )
    new = 0
    for e in entries:
        inst = existing.get(e.ticker)
        if inst is None:
            inst = Instrument(
                type=InstrumentType.STOCK,
                data_source=provider.name,
                ticker=e.ticker,
                name=e.name,
                currency=e.currency,
            )
            session.add(inst)
            session.flush()
            new += 1
        if inst.id not in members:
            session.add(UniverseMember(universe=code, instrument_id=inst.id))
    session.commit()
    return new, len(entries)


def universe_instruments(session: Session, code: str) -> list[Instrument]:
    return list(
        session.scalars(
            select(Instrument)
            .join(UniverseMember)
            .where(UniverseMember.universe == code)
            .order_by(Instrument.name)
        )
    )


def update_fundamentals(
    session: Session,
    provider: FundamentalsProvider,
    instrument: Instrument,
    today: date | None = None,
) -> tuple[IngestionStatus, int, str]:
    today = today or date.today()
    started = datetime.now(UTC)
    try:
        data = provider.company(instrument.ticker)

        profile = asdict(data.profile)
        stmt = insert(CompanyProfile).values(instrument_id=instrument.id, **profile)
        session.execute(
            stmt.on_conflict_do_update(
                index_elements=[CompanyProfile.instrument_id],
                set_={**profile, "updated_at": datetime.now(UTC)},
            )
        )
        if data.profile.sector:
            instrument.sector = data.profile.sector

        snap = {k: v for k, v in data.snapshot.values.items() if v is not None}
        snap |= {k: v for k, v in (data.calendar or {}).items() if v is not None}
        stmt = insert(MarketSnapshot).values(
            instrument_id=instrument.id, date=today, source=provider.name, **snap
        )
        session.execute(
            stmt.on_conflict_do_update(
                index_elements=[
                    MarketSnapshot.instrument_id,
                    MarketSnapshot.date,
                    MarketSnapshot.source,
                ],
                set_=snap,
            )
            if snap
            else stmt.on_conflict_do_nothing()
        )

        rows = [
            {
                "instrument_id": instrument.id,
                "source": provider.name,
                "statement": i.statement,
                "period_type": i.period_type,
                "period_end": i.period_end,
                "item": i.item[:120],
                "value": i.value,
            }
            for i in data.items
        ]
        # PostgreSQL limita los parámetros por consulta: se inserta por bloques.
        for chunk in (rows[i : i + 1000] for i in range(0, len(rows), 1000)):
            stmt = insert(FinancialItem).values(chunk)
            session.execute(
                stmt.on_conflict_do_update(
                    index_elements=[
                        FinancialItem.instrument_id,
                        FinancialItem.source,
                        FinancialItem.statement,
                        FinancialItem.period_type,
                        FinancialItem.period_end,
                        FinancialItem.item,
                    ],
                    set_={"value": stmt.excluded.value, "fetched_at": datetime.now(UTC)},
                )
            )
        # Previsiones de los analistas del día (una fila por periodo).
        for est in data.estimates:
            values = {k: v for k, v in est.values.items() if v is not None}
            stmt = insert(AnalystEstimate).values(
                instrument_id=instrument.id, date=today, period=est.period, **values
            )
            session.execute(
                stmt.on_conflict_do_update(
                    index_elements=[
                        AnalystEstimate.instrument_id,
                        AnalystEstimate.date,
                        AnalystEstimate.period,
                    ],
                    set_=values,
                )
                if values
                else stmt.on_conflict_do_nothing()
            )
        # Operaciones de directivos (las nuevas; las repetidas se ignoran).
        insiders.store(session, instrument, data.insiders)
        if not rows:
            status, message = IngestionStatus.WARNING, "la fuente no tiene cuentas de esta empresa"
        else:
            status, message = IngestionStatus.OK, ""
        saved = len(rows)
    except Exception as e:  # se registra y se sigue con la siguiente empresa
        session.rollback()
        status, message, saved = IngestionStatus.ERROR, f"{type(e).__name__}: {e}", 0

    session.add(
        PriceIngestion(
            instrument_id=instrument.id,
            kind="fundamentals",
            started_at=started,
            finished_at=datetime.now(UTC),
            status=status,
            rows_saved=saved,
            message=message[:2000] or None,
        )
    )
    session.commit()
    return status, saved, message


def update_universe(
    session: Session,
    fundamentals: FundamentalsProvider,
    prices: PriceProvider | None,
    code: str,
    pause: float = 0.3,
    progress=print,
) -> list[tuple[Instrument, IngestionStatus, str]]:
    """Actualiza fundamentales (y precios, si se pasa `prices`) de todo un universo.

    `pause` deja unos segundos entre empresas para no saturar la fuente gratuita.
    """
    from app.market_data.ingestion import update_prices  # evita importación circular

    results = []
    instruments = universe_instruments(session, code)
    for n, inst in enumerate(instruments, 1):
        status, saved, message = update_fundamentals(session, fundamentals, inst)
        if prices is not None:
            update_prices(session, prices, inst)
            session.commit()
        progress(f"[{n}/{len(instruments)}] {status:<7} {inst.ticker:<10} {saved:>5} partidas")
        results.append((inst, status, message))
        time.sleep(pause)

    # Tipos de cambio de las monedas en que presentan cuentas las empresas.
    currencies = set(session.scalars(select(CompanyProfile.financial_currency).distinct()))
    progress(f"Tipos de cambio: {update_fx(session, currencies)}")
    return results
