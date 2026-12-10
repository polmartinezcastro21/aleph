"""API de fiscalidad: ganancias por FIFO, resumen del IRPF y simulador de ventas."""

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete

from app.api.deps import CurrentUser, SessionDep
from app.models import Instrument, InstrumentType, PriorLoss
from app.portfolio.calc import OversellError
from app.tax import pdf, service
from app.tax.fifo import Disposal, LotUsed

router = APIRouter(prefix="/api/tax", tags=["fiscalidad"])

# Apartado de la declaración (Renta Web) en el que va cada tipo de valor.
CATEGORY = {
    InstrumentType.STOCK: "Acciones cotizadas",
    InstrumentType.ETF: "ETF (instituciones de inversión colectiva cotizadas)",
    InstrumentType.FUND: "Fondos de inversión (reembolsos de IIC)",
}


class Ref(BaseModel):
    id: int
    name: str
    ticker: str
    isin: str | None
    type: InstrumentType


def _ref(i: Instrument) -> Ref:
    return Ref(id=i.id, name=i.name, ticker=i.ticker, isin=i.isin, type=i.type)


class LotOut(BaseModel):
    acquired: date
    quantity: float
    cost: float
    origin_instrument_id: int


class DisposalOut(BaseModel):
    id: int
    date: date
    instrument: Ref
    category: str
    quantity: float
    proceeds: float
    cost: float
    gain: float
    blocked_loss: float
    released_loss: float
    taxable: float
    lots: list[LotOut]


class DividendOut(BaseModel):
    id: int
    date: date
    instrument: Ref
    gross: float
    fees: float
    withholding: float
    spanish: bool


class TransferOut(BaseModel):
    date: date
    source: Ref
    target: Ref
    value: float
    cost: float
    deferred_gain: float  # ganancia que no tributa gracias al traspaso


class CarryOut(BaseModel):
    year: int
    bucket: str
    amount: float


class YearOut(BaseModel):
    year: int
    gains: float
    dividends: float
    cross_compensation: float
    carry_used: list[CarryOut]
    carry_expired: list[CarryOut]
    carry_out: list[CarryOut]
    gp_balance: float
    rcm_balance: float
    base: float
    tax: float
    double_taxation: float
    withholding_es: float
    to_pay: float
    marginal_rate: float


class PositionLotOut(BaseModel):
    acquired: date
    quantity: float
    cost: float
    deferred_loss: float


class PositionOut(BaseModel):
    instrument: Ref
    quantity: float
    cost: float
    value: float | None
    gain: float | None
    price_date: date | None
    recent_buy: date | None
    window_months: int
    deferred_loss: float
    lots: list[PositionLotOut]


class ReportOut(BaseModel):
    years: list[YearOut]
    disposals: list[DisposalOut]
    dividends: list[DividendOut]
    transfers: list[TransferOut]
    positions: list[PositionOut]
    warnings: list[str]


class SimulationIn(BaseModel):
    instrument_id: int
    quantity: float = Field(gt=0)


class SimulationOut(BaseModel):
    instrument: Ref
    quantity: float
    price_eur: float
    proceeds: float
    cost: float
    gain: float
    taxable: float
    lots: list[LotOut]
    year: int
    tax_before: float
    tax_after: float
    extra_tax: float
    blocked: bool


def _lots(lots: list[LotUsed]) -> list[LotOut]:
    return [LotOut(**lot.__dict__) for lot in lots]


def _disposal(d: Disposal, inst: Instrument) -> DisposalOut:
    return DisposalOut(
        id=d.id,
        date=d.date,
        instrument=_ref(inst),
        category=CATEGORY.get(inst.type, "Otros"),
        quantity=d.quantity,
        proceeds=d.proceeds,
        cost=d.cost,
        gain=d.gain,
        blocked_loss=d.blocked_loss,
        released_loss=d.released_loss,
        taxable=d.taxable,
        lots=_lots(d.lots),
    )


def _carries(items) -> list[CarryOut]:
    return [CarryOut(year=c.year, bucket=c.bucket, amount=c.amount) for c in items]


@router.get("/report")
def get_report(session: SessionDep, user: CurrentUser) -> ReportOut:
    try:
        r = service.report(session, user.id)
    except OversellError as e:
        raise HTTPException(422, str(e)) from e
    inst = r.instruments
    return ReportOut(
        years=[
            YearOut(
                **{
                    k: v
                    for k, v in y.__dict__.items()
                    if k not in ("carry_used", "carry_expired", "carry_out")
                },
                carry_used=_carries(y.carry_used),
                carry_expired=_carries(y.carry_expired),
                carry_out=_carries(y.carry_out),
            )
            for y in r.years
        ],
        disposals=[_disposal(d, inst[d.instrument_id]) for d in r.disposals],
        dividends=[
            DividendOut(
                id=d.id,
                date=d.date,
                instrument=_ref(inst[d.instrument_id]),
                gross=d.gross,
                fees=d.fees,
                withholding=d.withholding,
                spanish=service.is_spanish(inst[d.instrument_id]),
            )
            for d in r.dividends
        ],
        transfers=[
            TransferOut(
                date=t.date,
                source=_ref(inst[t.from_instrument_id]),
                target=_ref(inst[t.to_instrument_id]),
                value=t.value,
                cost=t.cost,
                deferred_gain=t.value - t.cost,
            )
            for t in r.transfers
        ],
        positions=[
            PositionOut(
                instrument=_ref(p.instrument),
                quantity=p.quantity,
                cost=p.cost,
                value=p.value,
                gain=p.gain,
                price_date=p.price_date,
                recent_buy=p.recent_buy,
                window_months=service.WINDOW_MONTHS.get(p.instrument.type.value, 2),
                deferred_loss=p.deferred_loss,
                lots=[
                    PositionLotOut(
                        acquired=lot.acquired,
                        quantity=lot.quantity,
                        cost=lot.cost,
                        deferred_loss=lot.deferred_loss,
                    )
                    for lot in p.lots
                ],
            )
            for p in r.positions
        ],
        warnings=r.warnings,
    )


@router.post("/simulate")
def simulate(body: SimulationIn, session: SessionDep, user: CurrentUser) -> SimulationOut:
    try:
        s = service.simulate_sale(session, user.id, body.instrument_id, body.quantity)
    except (ValueError, OversellError) as e:
        raise HTTPException(422, str(e)) from e
    d = s.disposal
    return SimulationOut(
        instrument=_ref(s.instrument),
        quantity=s.quantity,
        price_eur=s.price_eur,
        proceeds=d.proceeds,
        cost=d.cost,
        gain=d.gain,
        taxable=d.taxable,
        lots=_lots(d.lots),
        year=s.year,
        tax_before=s.tax_before,
        tax_after=s.tax_after,
        extra_tax=s.extra_tax,
        blocked=s.blocked,
    )


class MonthOut(BaseModel):
    month: str
    gains: float
    dividends: float
    withholding: float
    ytd_base_items: float
    ytd_tax: float


@router.get("/months")
def months(session: SessionDep, user: CurrentUser) -> list[MonthOut]:
    """Lo fiscal mes a mes, con lo acumulado del año hasta cada mes."""
    try:
        r = service.report(session, user.id)
    except OversellError as e:
        raise HTTPException(422, str(e)) from e
    return [MonthOut(**m.__dict__) for m in service.monthly_breakdown(r)]


@router.get("/report.pdf")
def report_pdf(
    year: int, session: SessionDep, user: CurrentUser, month: int | None = None
) -> Response:
    """Informe fiscal del año (o de un mes) en PDF. Se genera al momento, no se guarda."""
    if not 2000 <= year <= date.today().year:
        raise HTTPException(422, "Año no válido")
    if month is not None and not 1 <= month <= 12:
        raise HTTPException(422, "Mes no válido")
    try:
        r = service.report(session, user.id)
    except OversellError as e:
        raise HTTPException(422, str(e)) from e
    content = pdf.render(r, year, user.name, month)
    name = f"informe-fiscal-{year}" + (f"-{month:02d}" if month else "")
    return Response(
        content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{name}.pdf"'},
    )


class PriorLossIn(BaseModel):
    year: int = Field(ge=2000, le=2100)
    bucket: str = Field(pattern="^(gp|rcm)$")
    amount: float = Field(gt=0, le=100_000_000)


@router.get("/prior-losses")
def get_prior_losses(session: SessionDep, user: CurrentUser) -> list[CarryOut]:
    return _carries(service.prior_losses(session, user.id))


@router.put("/prior-losses")
def put_prior_losses(
    body: list[PriorLossIn], session: SessionDep, user: CurrentUser
) -> list[CarryOut]:
    """Sustituye la lista entera: las pérdidas pendientes de la última declaración."""
    first_app_year = date.today().year
    for item in body:
        if item.year >= first_app_year:
            raise HTTPException(422, "Solo pérdidas de años anteriores al actual")
    if len({(i.year, i.bucket) for i in body}) != len(body):
        raise HTTPException(422, "Hay años repetidos en el mismo apartado")
    session.execute(delete(PriorLoss).where(PriorLoss.user_id == user.id))
    for item in body:
        session.add(PriorLoss(user_id=user.id, year=item.year, bucket=item.bucket,
                              amount=Decimal(str(round(item.amount, 2)))))  # fmt: skip
    session.commit()
    return _carries(service.prior_losses(session, user.id))
