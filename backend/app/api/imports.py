"""API para importar el extracto del bróker (Excel o CSV) en una cartera."""

import json
from datetime import date
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.deps import CurrentUser, SessionDep
from app.api.exports import refresh_later
from app.api.instruments import ProviderDep
from app.api.portfolios import _check_consistent, _get_portfolio
from app.importers import service
from app.importers.parse import FIELD_LABEL, parse_table
from app.importers.reader import UnreadableFile, read_table
from app.market_data.ingestion import InstrumentAlreadyExists, add_instrument, update_prices
from app.market_data.provider import InstrumentNotFound
from app.models import Instrument, TransactionType
from app.portfolio import service as portfolio_service

router = APIRouter(prefix="/api/portfolios", tags=["importar"])

MAX_BYTES = 5 * 1024 * 1024


class PreviewRowOut(BaseModel):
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
    status: str
    message: str | None
    pair: int | None


class PreviewOut(BaseModel):
    columns: list[str]
    header_row: int | None
    mapping: dict[str, list[int]]
    missing: list[str]
    field_labels: dict[str, str]
    rows: list[PreviewRowOut]


class ImportRowIn(BaseModel):
    date: date
    type: TransactionType
    instrument_id: int | None = None
    isin: str | None = None  # si no hay instrument_id, se da de alta buscándolo por ISIN
    quantity: float = Field(gt=0)
    price: float = Field(ge=0)
    fees: float = Field(0, ge=0)
    withholding: float = Field(0, ge=0)
    pair: int | None = None


class ImportIn(BaseModel):
    rows: list[ImportRowIn] = Field(min_length=1, max_length=5000)


class ImportOut(BaseModel):
    created: int
    new_instruments: list[str]


@router.post("/{portfolio_id}/import/preview")
async def import_preview(
    portfolio_id: int,
    session: SessionDep,
    user: CurrentUser,
    file: Annotated[UploadFile, File()],
    mapping: Annotated[str | None, Form()] = None,
) -> PreviewOut:
    """Lee el archivo y enseña lo que se importaría. No guarda nada."""
    _get_portfolio(session, user, portfolio_id)
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "El archivo es demasiado grande (máximo 5 MB)")
    try:
        table = read_table(data, file.filename or "")
    except UnreadableFile as e:
        raise HTTPException(422, str(e)) from e
    except Exception as e:  # archivo dañado o de un tipo que no es una tabla
        raise HTTPException(422, "No se puede leer el archivo: ¿es un Excel o un CSV?") from e
    chosen = None
    if mapping:
        try:
            chosen = {k: [int(c) for c in v] for k, v in json.loads(mapping).items() if v}
        except (ValueError, TypeError, AttributeError) as e:
            raise HTTPException(422, "Asignación de columnas no válida") from e
    parsed = parse_table(table, chosen)
    rows = service.preview(session, portfolio_id, parsed.rows) if not parsed.missing else []
    return PreviewOut(
        columns=parsed.columns,
        header_row=parsed.header_row,
        mapping=parsed.mapping,
        missing=parsed.missing,
        field_labels=FIELD_LABEL,
        rows=[PreviewRowOut(**r.__dict__) for r in rows],
    )


@router.post("/{portfolio_id}/import", status_code=201)
def import_rows(
    portfolio_id: int,
    body: ImportIn,
    session: SessionDep,
    user: CurrentUser,
    provider: ProviderDep,
    tasks: BackgroundTasks,
) -> ImportOut:
    """Guarda las filas confirmadas: todas o ninguna."""
    portfolio = _get_portfolio(session, user, portfolio_id)
    new_instruments: dict[str, Instrument] = {}
    rows = []
    for r in body.rows:
        instrument_id = r.instrument_id
        if instrument_id is None:
            if not r.isin:
                raise HTTPException(422, f"Falta el valor de la operación del {r.date}")
            inst = new_instruments.get(r.isin)
            if inst is None:
                try:
                    inst = add_instrument(session, provider, r.isin, isin=r.isin)
                except InstrumentNotFound as e:
                    session.rollback()
                    raise HTTPException(
                        422, f"No se encuentra el ISIN {r.isin} en la fuente de datos"
                    ) from e
                except InstrumentAlreadyExists:
                    inst = session.scalar(select(Instrument).where(Instrument.isin == r.isin))
                new_instruments[r.isin] = inst
            instrument_id = inst.id
        elif session.get(Instrument, instrument_id) is None:
            raise HTTPException(404, "Instrumento no encontrado")
        if r.date > date.today():
            raise HTTPException(422, f"La operación del {r.date} tiene fecha futura")
        rows.append(
            service.ImportRow(
                date=r.date,
                type=r.type,
                instrument_id=instrument_id,
                quantity=r.quantity,
                price=r.price,
                fees=r.fees,
                withholding=r.withholding if r.type == TransactionType.DIVIDEND else 0.0,
                pair=r.pair,
            )
        )

    txs = service.build_transactions(portfolio.id, rows)
    try:
        _check_consistent(
            [*portfolio_service.load_txs(session, portfolio.id)]
            + [portfolio_service.to_tx(t) for t in txs]
        )
    except HTTPException:
        session.rollback()
        raise
    session.add_all(txs)
    session.flush()
    service.link_transfers(rows, txs)
    for inst in new_instruments.values():
        update_prices(session, provider, inst)
    session.commit()
    refresh_later(tasks, user)
    return ImportOut(created=len(txs), new_instruments=[i.name for i in new_instruments.values()])
