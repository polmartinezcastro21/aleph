"""API de carteras y operaciones."""

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, SessionDep
from app.models import (
    Instrument,
    InstrumentType,
    Portfolio,
    PortfolioKind,
    Transaction,
    TransactionType,
)
from app.portfolio import service
from app.portfolio.calc import OversellError, build_positions

router = APIRouter(prefix="/api/portfolios", tags=["carteras"])


# ---------- Esquemas ----------


class PortfolioIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    broker: str | None = Field(default=None, max_length=100)
    kind: PortfolioKind = PortfolioKind.REAL


class PortfolioOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    broker: str | None
    kind: PortfolioKind
    transaction_count: int = 0


class TransactionIn(BaseModel):
    instrument_id: int
    type: TransactionType
    date: date
    quantity: Decimal = Field(gt=0)
    # Si no se indica, se usa el precio publicado ese día (útil en carteras de práctica).
    price: Decimal | None = Field(default=None, ge=0)
    fees: Decimal = Field(default=Decimal("0"), ge=0)
    note: str | None = None


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    instrument_id: int
    instrument_name: str
    type: TransactionType
    date: date
    quantity: Decimal
    price: Decimal
    fees: Decimal
    amount: Decimal
    note: str | None


class InstrumentRef(BaseModel):
    id: int
    name: str
    ticker: str
    type: InstrumentType
    currency: str


class PositionOut(BaseModel):
    instrument: InstrumentRef
    quantity: float
    avg_price: float | None
    cost_basis: float
    last_price: float | None
    last_price_date: date | None
    market_value: float
    unrealized_pnl: float
    unrealized_pct: float | None
    weight: float
    realized_pnl: float
    dividends: float


class SummaryOut(BaseModel):
    as_of: date | None
    start_date: date | None
    value: float
    invested: float
    cost_basis: float
    unrealized_pnl: float
    realized_pnl: float
    dividends: float
    fees: float
    total_pnl: float
    twr: float | None
    twr_annual: float | None
    xirr: float | None
    positions: list[PositionOut]


class HistoryPointOut(BaseModel):
    date: date
    value: float
    invested: float
    twr: float
    benchmark_value: float | None


# ---------- Utilidades ----------


def _get_portfolio(session: SessionDep, user: CurrentUser, portfolio_id: int) -> Portfolio:
    portfolio = session.get(Portfolio, portfolio_id)
    if portfolio is None or portfolio.user_id != user.id:  # nadie ve carteras ajenas
        raise HTTPException(404, "Cartera no encontrada")
    return portfolio


def _tx_out(t: Transaction) -> TransactionOut:
    return TransactionOut(
        id=t.id,
        instrument_id=t.instrument_id,
        instrument_name=t.instrument.name,
        type=t.type,
        date=t.date,
        quantity=t.quantity,
        price=t.price,
        fees=t.fees,
        amount=t.quantity * t.price,
        note=t.note,
    )


def _check_consistent(txs: list) -> None:
    try:
        build_positions(txs)
    except OversellError as e:
        raise HTTPException(422, str(e)) from e


# ---------- Carteras ----------


@router.get("")
def list_portfolios(session: SessionDep, user: CurrentUser) -> list[PortfolioOut]:
    rows = session.execute(
        select(Portfolio, func.count(Transaction.id))
        .outerjoin(Transaction)
        .where(Portfolio.user_id == user.id)
        .group_by(Portfolio.id)
        .order_by(Portfolio.kind, Portfolio.name)
    ).all()
    return [
        PortfolioOut.model_validate(p).model_copy(update={"transaction_count": n}) for p, n in rows
    ]


@router.post("", status_code=201)
def create_portfolio(body: PortfolioIn, session: SessionDep, user: CurrentUser) -> PortfolioOut:
    portfolio = Portfolio(user_id=user.id, **body.model_dump())
    session.add(portfolio)
    try:
        session.commit()
    except IntegrityError as e:
        session.rollback()
        raise HTTPException(409, f"Ya tienes una cartera llamada «{body.name}»") from e
    return PortfolioOut.model_validate(portfolio)


@router.delete("/{portfolio_id}", status_code=204)
def delete_portfolio(portfolio_id: int, session: SessionDep, user: CurrentUser) -> None:
    session.delete(_get_portfolio(session, user, portfolio_id))
    session.commit()


# ---------- Operaciones ----------


@router.get("/{portfolio_id}/transactions")
def list_transactions(
    portfolio_id: int, session: SessionDep, user: CurrentUser
) -> list[TransactionOut]:
    _get_portfolio(session, user, portfolio_id)
    rows = session.scalars(
        select(Transaction)
        .where(Transaction.portfolio_id == portfolio_id)
        .order_by(Transaction.date.desc(), Transaction.id.desc())
    )
    return [_tx_out(t) for t in rows]


@router.post("/{portfolio_id}/transactions", status_code=201)
def create_transaction(
    portfolio_id: int, body: TransactionIn, session: SessionDep, user: CurrentUser
) -> TransactionOut:
    portfolio = _get_portfolio(session, user, portfolio_id)
    if session.get(Instrument, body.instrument_id) is None:
        raise HTTPException(404, "Instrumento no encontrado")
    if body.date > date.today():
        raise HTTPException(422, "La fecha no puede ser futura")

    price = body.price
    if price is None:
        published = service.price_on(session, body.instrument_id, body.date)
        if published is None:
            raise HTTPException(422, "No hay precio publicado para esa fecha: indícalo a mano")
        price = published.close

    tx = Transaction(
        portfolio_id=portfolio.id,
        instrument_id=body.instrument_id,
        type=body.type,
        date=body.date,
        quantity=body.quantity,
        price=price,
        fees=body.fees,
        note=body.note,
    )
    # Antes de guardar: ¿sigue cuadrando la cartera con esta operación?
    _check_consistent([*service.load_txs(session, portfolio.id), service.to_tx(tx)])
    session.add(tx)
    session.commit()
    return _tx_out(tx)


@router.delete("/{portfolio_id}/transactions/{transaction_id}", status_code=204)
def delete_transaction(
    portfolio_id: int, transaction_id: int, session: SessionDep, user: CurrentUser
) -> None:
    _get_portfolio(session, user, portfolio_id)
    tx = session.get(Transaction, transaction_id)
    if tx is None or tx.portfolio_id != portfolio_id:
        raise HTTPException(404, "Operación no encontrada")
    # Borrar una compra puede dejar ventas "en el aire": se comprueba antes.
    remaining = [t for t in service.load_txs(session, portfolio_id) if t.id != transaction_id]
    _check_consistent(remaining)
    session.delete(tx)
    session.commit()


# ---------- Resumen e histórico ----------


@router.get("/{portfolio_id}/summary")
def get_summary(portfolio_id: int, session: SessionDep, user: CurrentUser) -> SummaryOut:
    s = service.summary(session, _get_portfolio(session, user, portfolio_id))
    data = s.__dict__ | {
        "positions": [
            PositionOut(
                **(
                    p.__dict__
                    | {
                        "instrument": InstrumentRef(
                            id=p.instrument.id,
                            name=p.instrument.name,
                            ticker=p.instrument.ticker,
                            type=p.instrument.type,
                            currency=p.instrument.currency,
                        )
                    }
                )
            )
            for p in s.positions
        ]
    }
    return SummaryOut(**data)


@router.get("/{portfolio_id}/history")
def get_history(
    portfolio_id: int, session: SessionDep, user: CurrentUser, benchmark_id: int | None = None
) -> list[HistoryPointOut]:
    portfolio = _get_portfolio(session, user, portfolio_id)
    return [
        HistoryPointOut(**p.__dict__) for p in service.history(session, portfolio, benchmark_id)
    ]
