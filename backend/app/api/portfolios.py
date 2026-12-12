"""API de carteras y operaciones."""

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, SessionDep
from app.api.exports import refresh_later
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
    # Retención de Hacienda (solo en dividendos).
    withholding: Decimal = Field(default=Decimal("0"), ge=0)
    note: str | None = None


class TransferIn(BaseModel):
    """Traspaso entre fondos: sale dinero de un fondo y entra en otro sin pasar por la cuenta."""

    date: date
    from_instrument_id: int
    from_quantity: Decimal = Field(gt=0)
    from_price: Decimal | None = Field(default=None, gt=0)
    to_instrument_id: int
    # Si no se indica, se calcula con el importe y el precio del fondo de destino.
    to_quantity: Decimal | None = Field(default=None, gt=0)
    to_price: Decimal | None = Field(default=None, gt=0)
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
    withholding: Decimal
    amount: Decimal
    transfer_group: int | None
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


class RiskOut(BaseModel):
    volatility: float
    risk_class: int
    word: str
    typical_low: float
    typical_high: float
    bad_year: float
    sentence: str
    weeks: int
    diversification: float  # cuánto baja el riesgo por combinar posiciones
    contributions: dict[int, float]  # instrumento → parte del riesgo total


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
    risk: RiskOut | None = None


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
        withholding=t.withholding or Decimal("0"),
        amount=t.quantity * t.price,
        transfer_group=t.transfer_group,
        note=t.note,
    )


def _price_or_published(
    session: SessionDep, instrument_id: int, day: date, price: Decimal | None
) -> Decimal:
    """El precio indicado o, si no hay, el publicado ese día (en fondos, el valor liquidativo)."""
    if price is not None:
        return price
    published = service.price_on(session, instrument_id, day)
    if published is None:
        raise HTTPException(422, "No hay precio publicado para esa fecha: indícalo a mano")
    return published.close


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
    portfolio_id: int,
    body: TransactionIn,
    session: SessionDep,
    user: CurrentUser,
    tasks: BackgroundTasks,
) -> TransactionOut:
    portfolio = _get_portfolio(session, user, portfolio_id)
    if session.get(Instrument, body.instrument_id) is None:
        raise HTTPException(404, "Instrumento no encontrado")
    if body.date > date.today():
        raise HTTPException(422, "La fecha no puede ser futura")
    if body.type in (TransactionType.TRANSFER_OUT, TransactionType.TRANSFER_IN):
        raise HTTPException(422, "Los traspasos se registran con el formulario de traspaso")
    if body.withholding and body.type != TransactionType.DIVIDEND:
        raise HTTPException(422, "La retención solo se aplica a los dividendos")

    price = _price_or_published(session, body.instrument_id, body.date, body.price)

    tx = Transaction(
        portfolio_id=portfolio.id,
        instrument_id=body.instrument_id,
        type=body.type,
        date=body.date,
        quantity=body.quantity,
        price=price,
        fees=body.fees,
        withholding=body.withholding,
        note=body.note,
    )
    # Antes de guardar: ¿sigue cuadrando la cartera con esta operación?
    _check_consistent([*service.load_txs(session, portfolio.id), service.to_tx(tx)])
    session.add(tx)
    session.commit()
    refresh_later(tasks, user)
    return _tx_out(tx)


@router.post("/{portfolio_id}/transfers", status_code=201)
def create_transfer(
    portfolio_id: int,
    body: TransferIn,
    session: SessionDep,
    user: CurrentUser,
    tasks: BackgroundTasks,
) -> list[TransactionOut]:
    portfolio = _get_portfolio(session, user, portfolio_id)
    source = session.get(Instrument, body.from_instrument_id)
    target = session.get(Instrument, body.to_instrument_id)
    if source is None or target is None:
        raise HTTPException(404, "Instrumento no encontrado")
    if source.id == target.id:
        raise HTTPException(422, "El fondo de origen y el de destino son el mismo")
    # Solo los fondos de inversión pueden traspasarse sin tributar (los ETF y acciones, no).
    if source.type != InstrumentType.FUND or target.type != InstrumentType.FUND:
        raise HTTPException(
            422, "Solo se pueden traspasar fondos de inversión (los ETF y las acciones, no)"
        )
    if body.date > date.today():
        raise HTTPException(422, "La fecha no puede ser futura")

    from_price = _price_or_published(session, source.id, body.date, body.from_price)
    amount = body.from_quantity * from_price
    to_quantity = body.to_quantity
    to_price = body.to_price
    if to_quantity is None:
        to_price = _price_or_published(session, target.id, body.date, to_price)
        to_quantity = (amount / to_price).quantize(Decimal("0.000001"))
    elif to_price is None:
        to_price = (amount / to_quantity).quantize(Decimal("0.000001"))

    out = Transaction(
        portfolio_id=portfolio.id,
        instrument_id=source.id,
        type=TransactionType.TRANSFER_OUT,
        date=body.date,
        quantity=body.from_quantity,
        price=from_price,
        fees=Decimal("0"),
        note=body.note,
    )
    _check_consistent([*service.load_txs(session, portfolio.id), service.to_tx(out)])
    session.add(out)
    session.flush()  # para tener el id de la salida, que agrupa las dos operaciones
    out.transfer_group = out.id
    into = Transaction(
        portfolio_id=portfolio.id,
        instrument_id=target.id,
        type=TransactionType.TRANSFER_IN,
        date=body.date,
        quantity=to_quantity,
        price=to_price,
        fees=Decimal("0"),
        transfer_group=out.id,
        note=body.note,
    )
    session.add(into)
    session.commit()
    refresh_later(tasks, user)
    return [_tx_out(out), _tx_out(into)]


@router.delete("/{portfolio_id}/transactions/{transaction_id}", status_code=204)
def delete_transaction(
    portfolio_id: int,
    transaction_id: int,
    session: SessionDep,
    user: CurrentUser,
    tasks: BackgroundTasks,
) -> None:
    _get_portfolio(session, user, portfolio_id)
    tx = session.get(Transaction, transaction_id)
    if tx is None or tx.portfolio_id != portfolio_id:
        raise HTTPException(404, "Operación no encontrada")
    # Un traspaso son dos operaciones: se borran juntas.
    group = [tx]
    if tx.transfer_group is not None:
        group = list(
            session.scalars(
                select(Transaction).where(
                    Transaction.portfolio_id == portfolio_id,
                    Transaction.transfer_group == tx.transfer_group,
                )
            )
        )
    ids = {t.id for t in group}
    # Borrar una compra puede dejar ventas "en el aire": se comprueba antes.
    remaining = [t for t in service.load_txs(session, portfolio_id) if t.id not in ids]
    _check_consistent(remaining)
    for t in group:
        session.delete(t)
    session.commit()
    refresh_later(tasks, user)


# ---------- Resumen e histórico ----------


@router.get("/{portfolio_id}/summary")
def get_summary(portfolio_id: int, session: SessionDep, user: CurrentUser) -> SummaryOut:
    s = service.summary(session, _get_portfolio(session, user, portfolio_id))
    risk = None
    if s.risk:
        v = s.risk.view
        risk = RiskOut(
            volatility=v.volatility,
            risk_class=v.risk_class,
            word=v.word,
            typical_low=v.typical_low,
            typical_high=v.typical_high,
            bad_year=v.bad_year,
            sentence=v.sentence,
            weeks=s.risk.weeks,
            diversification=s.risk.diversification,
            contributions=s.risk.contributions,
        )
    data = s.__dict__ | {
        "risk": risk,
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
        ],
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


@router.get("/{portfolio_id}/xray")
def get_xray(portfolio_id: int, session: SessionDep, user: CurrentUser) -> dict:
    """Rayos X: qué empresas, sectores y zonas tienes de verdad, mirando dentro de los fondos."""
    from app.funds.xray import Holding, xray
    from app.market_data.fx import latest_rates
    from app.models import CompanyProfile, FundProfile

    s = service.summary(session, _get_portfolio(session, user, portfolio_id))
    open_ = [p for p in s.positions if p.quantity > 1e-9 and p.market_value > 0]
    ids = [p.instrument.id for p in open_]
    funds = {
        f.instrument_id: f
        for f in session.scalars(select(FundProfile).where(FundProfile.instrument_id.in_(ids)))
    }
    companies = {
        c.instrument_id: c
        for c in session.scalars(
            select(CompanyProfile).where(CompanyProfile.instrument_id.in_(ids))
        )
    }
    rates = latest_rates(session)
    holdings = []
    for p in open_:
        i, f, c = p.instrument, funds.get(p.instrument.id), companies.get(p.instrument.id)
        rate = rates.get((i.currency or "EUR").upper(), 1.0)
        holdings.append(
            Holding(
                id=i.id, name=i.name, ticker=i.ticker,
                kind="stock" if f is None and i.type == "stock" else "fund",
                value=p.market_value * rate,
                category=f.category if f else None,
                top_holdings=f.top_holdings if f else None,
                sectors=f.sectors if f else None,
                asset_classes=f.asset_classes if f else None,
                sector=c.sector if c else None,
                country=c.country if c else None,
            )
        )  # fmt: skip
    return xray(holdings)
