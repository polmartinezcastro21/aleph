"""Vista previa e importación de un extracto en una cartera.

Dos pasos: primero se lee el archivo y se enseña qué se va a importar (sin guardar nada);
después se guardan las filas que el usuario confirma, todas a la vez o ninguna.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.importers.parse import ParsedRow
from app.models import Instrument, Transaction, TransactionType

# Un traspaso tarda unos días: la salida y la entrada pueden tener fechas distintas.
TRANSFER_DAYS = 10


@dataclass
class PreviewRow:
    row: int
    date: date | None
    type: TransactionType | None
    type_text: str
    isin: str | None
    name: str
    quantity: float | None
    price: float | None
    fees: float
    withholding: float
    currency: str | None
    instrument_id: int | None
    instrument_name: str | None
    status: str  # "new", "duplicate", "skip" o "new_instrument"
    message: str | None
    pair: int | None = None  # filas de un mismo traspaso comparten este número


def _find_instrument(session: Session, r: ParsedRow) -> Instrument | None:
    if r.isin:
        found = session.scalar(select(Instrument).where(Instrument.isin == r.isin))
        if found:
            return found
    if r.name:
        return session.scalar(
            select(Instrument).where(func.lower(Instrument.name) == r.name.lower()).limit(1)
        )
    return None


def _is_duplicate(session: Session, portfolio_id: int, r: ParsedRow, instrument_id: int) -> bool:
    rows = session.scalars(
        select(Transaction).where(
            Transaction.portfolio_id == portfolio_id,
            Transaction.instrument_id == instrument_id,
            Transaction.date == r.date,
            Transaction.type == r.type,
        )
    )
    return any(abs(float(t.quantity) - (r.quantity or 0)) < 1e-4 for t in rows)


def preview(session: Session, portfolio_id: int, parsed: list[ParsedRow]) -> list[PreviewRow]:
    out = []
    for r in parsed:
        inst = _find_instrument(session, r) if not r.skip else None
        status, message = "new", None
        if r.skip:
            status, message = "skip", r.skip
        elif inst is None and r.isin:
            status, message = "new_instrument", "Valor nuevo: se buscará por su ISIN al importar"
        elif inst is None:
            status, message = "skip", "Sin ISIN y sin un valor con ese nombre: añádelo antes"
        elif _is_duplicate(session, portfolio_id, r, inst.id):
            status, message = "duplicate", "Ya está en la cartera"
        elif r.currency and inst.currency and r.currency != inst.currency:
            message = f"El extracto está en {r.currency} y el valor cotiza en {inst.currency}"
        out.append(
            PreviewRow(
                row=r.row,
                date=r.date,
                type=r.type,
                type_text=r.type_text,
                isin=r.isin or (inst.isin if inst else None),
                name=r.name or (inst.name if inst else ""),
                quantity=r.quantity,
                price=r.price,
                fees=r.fees,
                withholding=r.withholding if r.type == TransactionType.DIVIDEND else 0.0,
                currency=r.currency,
                instrument_id=inst.id if inst else None,
                instrument_name=inst.name if inst else None,
                status=status,
                message=message,
            )
        )
    _pair_transfers(out)
    return out


def _pair_transfers(rows: list[PreviewRow]) -> None:
    """Junta cada salida de traspaso con la entrada más cercana de los días siguientes."""
    outs = [r for r in rows if r.type == TransactionType.TRANSFER_OUT and r.status != "skip"]
    ins = [r for r in rows if r.type == TransactionType.TRANSFER_IN and r.status != "skip"]
    for n, o in enumerate(sorted(outs, key=lambda r: (r.date, r.row)), start=1):
        candidates = [
            i
            for i in ins
            if i.pair is None and o.date <= i.date <= o.date + timedelta(days=TRANSFER_DAYS)
        ]
        if candidates:
            match = min(candidates, key=lambda i: (i.date, i.row))
            o.pair = match.pair = n
    for r in outs + ins:
        if r.pair is None:
            note = (
                "Traspaso sin su pareja en el archivo: si viene de otra entidad, añade la compra "
                "original para que el coste fiscal sea correcto"
            )
            r.message = f"{r.message}. {note}" if r.message else note


@dataclass
class ImportRow:
    date: date
    type: TransactionType
    instrument_id: int
    quantity: float
    price: float
    fees: float = 0.0
    withholding: float = 0.0
    pair: int | None = None


def build_transactions(portfolio_id: int, rows: list[ImportRow]) -> list[Transaction]:
    """Crea las operaciones; las dos mitades de cada traspaso quedan unidas después de guardar."""
    txs = []
    for r in sorted(rows, key=lambda r: r.date):
        txs.append(
            Transaction(
                portfolio_id=portfolio_id,
                instrument_id=r.instrument_id,
                type=r.type,
                date=r.date,
                quantity=round(r.quantity, 6),
                price=round(r.price, 6),
                fees=round(r.fees, 2),
                withholding=round(r.withholding, 2),
                note="Importado",
            )
        )
    return txs


def link_transfers(rows: list[ImportRow], txs: list[Transaction]) -> None:
    """Pone el mismo transfer_group (el id de la salida) a las dos operaciones de un traspaso."""
    ordered = sorted(rows, key=lambda r: r.date)
    by_pair: dict[int, list[Transaction]] = {}
    for r, t in zip(ordered, txs, strict=True):
        if r.pair is not None and r.type in (
            TransactionType.TRANSFER_OUT,
            TransactionType.TRANSFER_IN,
        ):
            by_pair.setdefault(r.pair, []).append(t)
    for pair in by_pair.values():
        out = next((t for t in pair if t.type == TransactionType.TRANSFER_OUT), None)
        if out is not None and len(pair) == 2:
            for t in pair:
                t.transfer_group = out.id


def auto_import(session: Session, portfolio, parsed: list[ParsedRow], provider) -> int:
    """Importa sin preguntar lo nuevo de un extracto (carpeta vigilada): salta lo repetido, lo
    anulado y lo que no se entiende; da de alta los valores nuevos por su ISIN. Todo o nada."""
    from app.market_data.ingestion import (
        InstrumentAlreadyExists,
        add_instrument,
        update_prices,
    )
    from app.market_data.provider import InstrumentNotFound
    from app.portfolio import service as portfolio_service
    from app.portfolio.calc import build_positions

    keep = [
        r for r in preview(session, portfolio.id, parsed) if r.status in ("new", "new_instrument")
    ]
    if not keep:
        return 0
    new: dict[str, Instrument] = {}
    rows = []
    for r in keep:
        inst_id = r.instrument_id
        if inst_id is None:
            inst = new.get(r.isin)
            if inst is None:
                try:
                    inst = add_instrument(session, provider, r.isin, isin=r.isin)
                except InstrumentNotFound:
                    continue  # valor desconocido para la fuente: se queda fuera
                except InstrumentAlreadyExists:
                    inst = session.scalar(select(Instrument).where(Instrument.isin == r.isin))
                new[r.isin] = inst
            inst_id = inst.id
        rows.append(
            ImportRow(r.date, r.type, inst_id, r.quantity, r.price, r.fees,
                      r.withholding if r.type == TransactionType.DIVIDEND else 0.0, r.pair)
        )  # fmt: skip
    txs = build_transactions(portfolio.id, rows)
    # Si con lo importado se venderían participaciones que no hay, no se importa nada.
    build_positions(
        [*portfolio_service.load_txs(session, portfolio.id)]
        + [portfolio_service.to_tx(t) for t in txs]
    )
    session.add_all(txs)
    session.flush()
    link_transfers(rows, txs)
    for inst in new.values():
        update_prices(session, provider, inst)
    session.commit()
    return len(txs)
