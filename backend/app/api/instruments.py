"""API de instrumentos y precios."""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from app.db import get_session
from app.market_data.ingestion import (
    InstrumentAlreadyExists,
    add_instrument,
    update_all,
    update_prices,
)
from app.market_data.provider import InstrumentNotFound, PriceProvider
from app.market_data.yahoo import YahooProvider
from app.models import Instrument, InstrumentType, Price, PriceIngestion
from app.portfolio import service

router = APIRouter(prefix="/api", tags=["datos de mercado"])

SessionDep = Annotated[Session, Depends(get_session)]


def get_provider() -> PriceProvider:
    return YahooProvider()


ProviderDep = Annotated[PriceProvider, Depends(get_provider)]


class InstrumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: InstrumentType
    isin: str | None
    ticker: str
    name: str
    currency: str
    market: str | None
    price_count: int = 0
    first_date: date | None = None
    last_date: date | None = None
    last_close: Decimal | None = None


class InstrumentCreate(BaseModel):
    query: str
    isin: str | None = None


class PriceOut(BaseModel):
    date: date
    close: Decimal
    adj_close: Decimal | None


class IngestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    instrument_id: int
    finished_at: datetime
    status: str
    rows_saved: int
    message: str | None


def _instrument_rows(session: Session, instrument_id: int | None = None) -> list[InstrumentOut]:
    # Alias: la subconsulta usa su propia copia de "prices", distinta de la del JOIN de fuera.
    p = aliased(Price)
    last_close = (
        select(p.close)
        .where(p.instrument_id == Instrument.id)
        .order_by(p.date.desc())
        .limit(1)
        .scalar_subquery()
    )
    stmt = (
        select(
            Instrument,
            func.count(Price.date),
            func.min(Price.date),
            func.max(Price.date),
            last_close,
        )
        .outerjoin(Price)
        .group_by(Instrument.id)
        .order_by(Instrument.name)
    )
    if instrument_id is not None:
        stmt = stmt.where(Instrument.id == instrument_id)
    return [
        InstrumentOut.model_validate(inst).model_copy(
            update={"price_count": n, "first_date": first, "last_date": last, "last_close": close}
        )
        for inst, n, first, last, close in session.execute(stmt).all()
    ]


@router.get("/instruments")
def list_instruments(session: SessionDep) -> list[InstrumentOut]:
    return _instrument_rows(session)


@router.post("/instruments", status_code=201)
def create_instrument(
    body: InstrumentCreate, session: SessionDep, provider: ProviderDep
) -> InstrumentOut:
    """Da de alta un instrumento (por ISIN o ticker) y descarga todo su histórico."""
    try:
        instrument = add_instrument(session, provider, body.query, isin=body.isin)
    except InstrumentNotFound as e:
        raise HTTPException(404, str(e)) from e
    except InstrumentAlreadyExists as e:
        raise HTTPException(409, str(e)) from e
    update_prices(session, provider, instrument)
    session.commit()
    return _instrument_rows(session, instrument.id)[0]


@router.get("/instruments/{instrument_id}/prices")
def list_prices(
    instrument_id: int, session: SessionDep, start: date | None = None
) -> list[PriceOut]:
    if session.get(Instrument, instrument_id) is None:
        raise HTTPException(404, "Instrumento no encontrado")
    stmt = select(Price).where(Price.instrument_id == instrument_id).order_by(Price.date)
    if start:
        stmt = stmt.where(Price.date >= start)
    return [
        PriceOut(date=p.date, close=p.close, adj_close=p.adj_close) for p in session.scalars(stmt)
    ]


@router.get("/instruments/{instrument_id}/price")
def price_on_date(instrument_id: int, on: date, session: SessionDep) -> PriceOut:
    """Último precio publicado en la fecha indicada o antes."""
    price = service.price_on(session, instrument_id, on)
    if price is None:
        raise HTTPException(404, "No hay precio para esa fecha")
    return PriceOut(date=price.date, close=price.close, adj_close=price.adj_close)


@router.post("/prices/update")
def update_all_prices(session: SessionDep, provider: ProviderDep) -> list[IngestionOut]:
    """Actualiza los precios de todos los instrumentos."""
    results = update_all(session, provider)
    return [
        IngestionOut(
            instrument_id=r.instrument.id,
            finished_at=datetime.now(),
            status=r.status,
            rows_saved=r.rows_saved,
            message=r.message or None,
        )
        for r in results
    ]


@router.get("/ingestions")
def list_ingestions(session: SessionDep, limit: int = 50) -> list[IngestionOut]:
    """Últimas actualizaciones de precios, con su resultado."""
    stmt = select(PriceIngestion).order_by(PriceIngestion.finished_at.desc()).limit(limit)
    return [IngestionOut.model_validate(i) for i in session.scalars(stmt)]
