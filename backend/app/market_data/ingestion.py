"""Alta de instrumentos y actualización de precios en la base de datos (proceso ETL).

- Extraer: pedir los precios a la fuente.
- Transformar: revisar su calidad (quality.py).
- Cargar: guardarlos sin duplicar (si un día ya existe, se actualiza).
"""

from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.market_data.provider import PriceProvider
from app.market_data.quality import check_prices
from app.models import IngestionStatus, Instrument, Price, PriceIngestion

# Se vuelven a pedir los últimos días ya guardados por si la fuente los ha corregido.
REFETCH_DAYS = 7
CHUNK_ROWS = 5000


class InstrumentAlreadyExists(Exception):
    pass


def add_instrument(
    session: Session, provider: PriceProvider, query: str, isin: str | None = None
) -> Instrument:
    """Da de alta un instrumento buscándolo por ISIN o ticker.

    `isin` permite indicarlo a mano cuando se busca por ticker (la fuente no siempre lo da).
    """
    info = provider.find(query)
    if isin:
        info = replace(info, isin=isin.strip().upper())
    existing = session.scalar(
        select(Instrument).where(
            or_(
                (Instrument.data_source == provider.name) & (Instrument.ticker == info.ticker),
                (Instrument.isin == info.isin) & Instrument.isin.is_not(None),
            )
        )
    )
    if existing:
        raise InstrumentAlreadyExists(f"{existing.name} ya está dado de alta (id {existing.id})")
    instrument = Instrument(
        type=info.type,
        isin=info.isin,
        data_source=provider.name,
        ticker=info.ticker,
        name=info.name,
        currency=info.currency,
        market=info.market,
    )
    session.add(instrument)
    session.flush()
    return instrument


@dataclass
class UpdateResult:
    instrument: Instrument
    status: IngestionStatus
    rows_saved: int
    message: str


def update_prices(
    session: Session, provider: PriceProvider, instrument: Instrument
) -> UpdateResult:
    started = datetime.now(UTC)
    last_date = session.scalar(
        select(func.max(Price.date)).where(Price.instrument_id == instrument.id)
    )
    start = last_date - timedelta(days=REFETCH_DAYS) if last_date else None

    try:
        bars = provider.history(instrument.ticker, start)
        report = check_prices(bars)
        rows = [
            {
                "instrument_id": instrument.id,
                "date": b.date,
                "close": b.close,
                "adj_close": b.adj_close,
            }
            for b in report.valid
        ]
        if rows:
            with session.begin_nested():  # si falla, se deshace solo esta carga
                # PostgreSQL admite como mucho 65.535 valores por consulta: se inserta por
                # bloques (el S&P 500 tiene ~25.000 días × 4 datos).
                for chunk in (rows[i : i + CHUNK_ROWS] for i in range(0, len(rows), CHUNK_ROWS)):
                    stmt = insert(Price).values(chunk)
                    stmt = stmt.on_conflict_do_update(
                        index_elements=[Price.instrument_id, Price.date],
                        set_={"close": stmt.excluded.close, "adj_close": stmt.excluded.adj_close},
                    )
                    session.execute(stmt)
        if not rows and not bars:
            status, message = IngestionStatus.WARNING, "la fuente no devolvió precios"
        elif report.has_issues:
            status, message = IngestionStatus.WARNING, report.summary()
        else:
            status, message = IngestionStatus.OK, ""
        saved = len(rows)
    except Exception as e:  # se registra el error y se sigue con el resto de instrumentos
        status, message, saved = IngestionStatus.ERROR, f"{type(e).__name__}: {e}", 0

    session.add(
        PriceIngestion(
            instrument_id=instrument.id,
            started_at=started,
            finished_at=datetime.now(UTC),
            status=status,
            rows_saved=saved,
            message=message[:2000] or None,
        )
    )
    session.flush()
    return UpdateResult(instrument, status, saved, message)


def update_all(session: Session, provider: PriceProvider) -> list[UpdateResult]:
    instruments = session.scalars(
        select(Instrument).where(Instrument.data_source == provider.name).order_by(Instrument.id)
    ).all()
    results = []
    for instrument in instruments:
        results.append(update_prices(session, provider, instrument))
        session.commit()  # cada instrumento se guarda por separado: un fallo no deshace el resto
    return results
