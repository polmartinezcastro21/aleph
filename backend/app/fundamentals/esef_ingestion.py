"""Carga de los informes oficiales ESEF (segunda fuente) en la base de datos."""

from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.fundamentals import esef
from app.fundamentals.provider import StatementItem
from app.models import (
    EsefFiling,
    FinancialItem,
    IngestionStatus,
    Instrument,
    PriceIngestion,
    UniverseMember,
)

SOURCE = "esef"


def link_leis(
    session: Session, code: str, entities: dict[str, str] | None = None
) -> list[tuple[Instrument, str, float]]:
    """Asigna el LEI a las empresas del universo que aún no lo tienen, emparejando nombres."""
    entities = entities if entities is not None else esef.list_entities("ES")
    taken = set(session.scalars(select(Instrument.lei).where(Instrument.lei.is_not(None))))
    pending = {
        i.id: i
        for i in session.scalars(
            select(Instrument)
            .join(UniverseMember)
            .where(UniverseMember.universe == code, Instrument.lei.is_(None))
        )
    }
    free = {lei: name for lei, name in entities.items() if lei not in taken}
    matches = esef.match_entities({k: i.name for k, i in pending.items()}, free)
    linked = []
    for inst_id, (lei, score) in matches.items():
        pending[inst_id].lei = lei
        linked.append((pending[inst_id], entities[lei], score))
    session.commit()
    return linked


def update_esef(
    session: Session,
    instrument: Instrument,
    max_filings: int = 3,
    list_filings: Callable[[str], list[esef.Filing]] = esef.entity_filings,
    fetch: Callable[[str], list[StatementItem]] = esef.fetch_filing,
) -> tuple[IngestionStatus, int, str]:
    """Descarga los informes nuevos de una empresa (los ya procesados no se repiten)."""
    started = datetime.now(UTC)
    saved, new_filings = 0, 0
    try:
        done = set(
            session.scalars(
                select(EsefFiling.period_end).where(EsefFiling.instrument_id == instrument.id)
            )
        )
        filings = [
            f for f in list_filings(instrument.lei)[-max_filings:] if f.period_end not in done
        ]
        for filing in filings:
            items = fetch(filing.json_url)
            rows = [
                {
                    "instrument_id": instrument.id,
                    "source": SOURCE,
                    "statement": i.statement,
                    "period_type": i.period_type,
                    "period_end": i.period_end,
                    "item": i.item,
                    "value": i.value,
                }
                for i in items
            ]
            if rows:
                stmt = insert(FinancialItem).values(rows)
                # Un informe nuevo corrige las cifras comparativas del anterior: gana el nuevo.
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
            session.add(
                EsefFiling(
                    instrument_id=instrument.id,
                    period_end=filing.period_end,
                    url=filing.json_url[:300],
                    facts_saved=len(rows),
                )
            )
            session.commit()
            saved += len(rows)
            new_filings += 1
        status = IngestionStatus.OK
        message = f"{new_filings} informes nuevos" if new_filings else "sin informes nuevos"
    except Exception as e:  # se registra y se sigue con la siguiente empresa
        session.rollback()
        status, message = IngestionStatus.ERROR, f"{type(e).__name__}: {e}"

    session.add(
        PriceIngestion(
            instrument_id=instrument.id,
            kind="esef",
            started_at=started,
            finished_at=datetime.now(UTC),
            status=status,
            rows_saved=saved,
            message=message[:2000],
        )
    )
    session.commit()
    return status, saved, message


def update_esef_universe(session: Session, code: str, progress=print) -> list[tuple]:
    linked = link_leis(session, code)
    if linked:
        progress(f"Empresas enlazadas con su LEI: {len(linked)}")
    instruments = list(
        session.scalars(
            select(Instrument)
            .join(UniverseMember)
            .where(UniverseMember.universe == code, Instrument.lei.is_not(None))
            .order_by(Instrument.name)
        )
    )
    results = []
    for n, inst in enumerate(instruments, 1):
        status, saved, message = update_esef(session, inst)
        progress(
            f"[{n}/{len(instruments)}] {status:<5} {inst.ticker:<10} {saved:>4} cifras · {message}"
        )
        results.append((inst, status, message))
    return results
