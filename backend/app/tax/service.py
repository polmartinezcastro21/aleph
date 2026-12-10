"""Une los cálculos fiscales (fifo.py, irpf.py) con la base de datos.

Solo cuentan las carteras reales: las de práctica no existen para Hacienda.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    FxRate,
    Instrument,
    Portfolio,
    PortfolioKind,
    PriorLoss,
    Transaction,
    TransactionType,
)
from app.portfolio.calc import PriceSeries
from app.portfolio.service import load_prices
from app.tax.fifo import (
    WINDOW_MONTHS,
    Disposal,
    Dividend,
    Lot,
    TaxEvent,
    TaxResult,
    Transfer,
    add_months,
    compute,
)
from app.tax.irpf import Carry, YearInput, YearResult, compute_years

SIMULATED_ID = -1


class FxTable:
    """Euros por unidad de cada moneda en cada fecha (el último cambio conocido)."""

    def __init__(self, session: Session, currencies: set[str]):
        wanted = {self._base(c) for c in currencies} - {"EUR"}
        points: dict[str, list[tuple[date, float]]] = defaultdict(list)
        if wanted:
            rows = session.execute(
                select(FxRate.currency, FxRate.date, FxRate.eur_per_unit).where(
                    FxRate.currency.in_(wanted)
                )
            )
            for cur, d, rate in rows:
                points[cur].append((d, float(rate)))
        self.series = {cur: PriceSeries(p) for cur, p in points.items()}
        self.missing: set[str] = set()

    @staticmethod
    def _base(currency: str) -> str:
        return "GBP" if currency == "GBp" else currency.upper()

    def rate(self, currency: str, day: date) -> float:
        factor = 0.01 if currency == "GBp" else 1.0  # las bolsas de Londres cotizan en peniques
        cur = self._base(currency)
        if cur == "EUR":
            return factor
        series = self.series.get(cur)
        value = (series.on(day) or (series.closes[0] if series else None)) if series else None
        if value is None:
            self.missing.add(cur)
            return factor
        return value * factor


@dataclass
class Book:
    """Todo lo necesario para los cálculos fiscales de un usuario."""

    events: list[TaxEvent]
    instruments: dict[int, Instrument]
    fx: FxTable

    @property
    def kinds(self) -> dict[int, str]:
        return {i: inst.type.value for i, inst in self.instruments.items()}


def load_book(session: Session, user_id: int) -> Book:
    rows = session.scalars(
        select(Transaction)
        .join(Portfolio)
        .where(Portfolio.user_id == user_id, Portfolio.kind == PortfolioKind.REAL)
    ).all()
    ids = {t.instrument_id for t in rows}
    instruments = {
        i.id: i for i in session.scalars(select(Instrument).where(Instrument.id.in_(ids)))
    }
    fx = FxTable(session, {i.currency for i in instruments.values()})
    events = []
    for t in rows:
        rate = fx.rate(instruments[t.instrument_id].currency, t.date)
        events.append(
            TaxEvent(
                id=t.id,
                date=t.date,
                instrument_id=t.instrument_id,
                type=t.type,
                quantity=float(t.quantity),
                amount_eur=float(t.quantity * t.price) * rate,
                fees_eur=float(t.fees) * rate,
                withholding_eur=float(t.withholding) * rate,
                transfer_group=t.transfer_group,
            )
        )
    return Book(events, instruments, fx)


def is_spanish(inst: Instrument) -> bool:
    """¿La empresa o el fondo es español? (cambia cómo se recuperan las retenciones)."""
    if inst.isin:
        return inst.isin.upper().startswith("ES")
    return inst.ticker.upper().endswith(".MC")


def prior_losses(session: Session, user_id: int) -> list[Carry]:
    rows = session.scalars(
        select(PriorLoss).where(PriorLoss.user_id == user_id).order_by(PriorLoss.year)
    )
    return [Carry(r.year, r.bucket, float(r.amount)) for r in rows]


def taxed_years(
    result: TaxResult, instruments: dict[int, Instrument], prior: list[Carry], today: date
) -> list[YearResult]:
    """Los años con su cuota. Con pérdidas anteriores se incluye el año actual aunque no haya
    operaciones, para ver qué queda pendiente."""
    inputs = year_inputs(result, instruments)
    if prior and all(i.year != today.year for i in inputs):
        inputs.append(YearInput(year=today.year, gains=0.0, dividends=0.0))
    return compute_years(inputs, prior)


def year_inputs(result: TaxResult, instruments: dict[int, Instrument]) -> list[YearInput]:
    by_year: dict[int, YearInput] = {}

    def year(y: int) -> YearInput:
        return by_year.setdefault(y, YearInput(year=y, gains=0.0, dividends=0.0))

    for d in result.disposals:
        year(d.date.year).gains += d.taxable
    for dv in result.dividends:
        y = year(dv.date.year)
        y.dividends += dv.gross - dv.fees
        if is_spanish(instruments[dv.instrument_id]):
            y.withholding_es += dv.withholding
        else:
            y.withholding_foreign += dv.withholding
            y.foreign_income += dv.gross - dv.fees
    return list(by_year.values())


@dataclass
class OpenPosition:
    instrument: Instrument
    quantity: float
    cost: float
    value: float | None  # valor actual en euros
    price_date: date | None
    lots: list[Lot]
    # Si se vendiera hoy con pérdidas, ¿la regla de los dos meses la aplazaría?
    recent_buy: date | None = None
    deferred_loss: float = 0.0

    @property
    def gain(self) -> float | None:
        return self.value - self.cost if self.value is not None else None


@dataclass
class TaxReport:
    years: list[YearResult]
    disposals: list[Disposal]
    dividends: list[Dividend]
    transfers: list[Transfer]
    positions: list[OpenPosition]
    instruments: dict[int, Instrument]
    warnings: list[str] = field(default_factory=list)
    prior: list[Carry] = field(default_factory=list)  # pérdidas anteriores a la app


def _positions(session: Session, book: Book, lots: list[Lot], today: date) -> list[OpenPosition]:
    by_inst: dict[int, list[Lot]] = defaultdict(list)
    for lot in lots:
        by_inst[lot.instrument_id].append(lot)
    prices = load_prices(session, set(by_inst))
    out = []
    for inst_id, group in by_inst.items():
        inst = book.instruments[inst_id]
        qty = sum(lot.quantity for lot in group)
        last = prices[inst_id].last_on(today) if prices.get(inst_id) else None
        value = qty * last[1] * book.fx.rate(inst.currency, today) if last else None
        months = WINDOW_MONTHS.get(inst.type.value, 2)
        since = add_months(today, -months)
        recent = [
            e.date
            for e in book.events
            if e.instrument_id == inst_id and e.type == TransactionType.BUY and e.date >= since
        ]
        out.append(
            OpenPosition(
                instrument=inst,
                quantity=qty,
                cost=sum(lot.cost for lot in group),
                value=value,
                price_date=last[0] if last else None,
                lots=sorted(group, key=lambda lot: lot.acquired),
                recent_buy=max(recent) if recent else None,
                deferred_loss=sum(lot.deferred_loss for lot in group),
            )
        )
    out.sort(key=lambda p: -(p.value or 0))
    return out


def report(session: Session, user_id: int, today: date | None = None) -> TaxReport:
    today = today or date.today()
    book = load_book(session, user_id)
    result = compute(book.events, book.kinds)
    prior = prior_losses(session, user_id)
    years = taxed_years(result, book.instruments, prior, today)
    warnings = list(result.warnings)
    if book.fx.missing:
        warnings.append(
            "Faltan tipos de cambio de "
            + ", ".join(sorted(book.fx.missing))
            + ": se han usado los importes sin convertir (ejecuta `python -m app.cli fx`)"
        )
    return TaxReport(
        years=years,
        disposals=result.disposals,
        dividends=result.dividends,
        transfers=result.transfers,
        positions=_positions(session, book, result.open_lots, today),
        instruments=book.instruments,
        warnings=warnings,
        prior=prior,
    )


@dataclass
class Simulation:
    instrument: Instrument
    quantity: float
    price_eur: float
    disposal: Disposal
    year: int
    tax_before: float
    tax_after: float
    blocked: bool  # la pérdida quedaría aplazada por compras recientes

    @property
    def extra_tax(self) -> float:
        return self.tax_after - self.tax_before


def simulate_sale(
    session: Session, user_id: int, instrument_id: int, quantity: float, today: date | None = None
) -> Simulation:
    """¿Qué pasaría fiscalmente si vendiera hoy `quantity` participaciones?"""
    today = today or date.today()
    book = load_book(session, user_id)
    inst = book.instruments.get(instrument_id)
    if inst is None:
        raise ValueError("No tienes ese valor en ninguna cartera real")
    last = load_prices(session, {instrument_id})[instrument_id].last_on(today)
    if last is None:
        raise ValueError("No hay precio publicado para ese valor")
    price_eur = last[1] * book.fx.rate(inst.currency, today)
    sale = TaxEvent(
        SIMULATED_ID, today, instrument_id, TransactionType.SELL, quantity, quantity * price_eur
    )

    prior = prior_losses(session, user_id)

    def tax_of(events: list[TaxEvent]) -> tuple[TaxResult, float]:
        result = compute(events, book.kinds)
        years = taxed_years(result, book.instruments, prior, today)
        return result, next((y.tax for y in years if y.year == today.year), 0.0)

    _, before = tax_of(book.events)
    result, after = tax_of([*book.events, sale])
    disposal = next(d for d in result.disposals if d.id == SIMULATED_ID)
    return Simulation(
        instrument=inst,
        quantity=quantity,
        price_eur=price_eur,
        disposal=disposal,
        year=today.year,
        tax_before=before,
        tax_after=after,
        blocked=disposal.blocked_loss < 0,
    )


@dataclass
class MonthTax:
    month: str  # AAAA-MM
    gains: float  # resultado declarable de las ventas de ese mes
    dividends: float  # dividendos netos de gastos
    withholding: float
    ytd_base_items: float  # ventas + dividendos acumulados del año hasta ese mes
    ytd_tax: float  # impuesto estimado del año con lo que va hasta ese mes


def month_key(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def monthly_breakdown(report: TaxReport) -> list[MonthTax]:
    """Lo fiscal mes a mes: qué pasó cada mes y cómo va el año hasta entonces."""
    months = sorted(
        {month_key(d.date) for d in report.disposals}
        | {month_key(d.date) for d in report.dividends}
    )
    out = []
    for m in months:
        y, mo = (int(x) for x in m.split("-"))
        end = date(y + (mo == 12), mo % 12 + 1, 1)  # primer día del mes siguiente
        upto = TaxResult(
            disposals=[d for d in report.disposals if d.date < end],
            dividends=[d for d in report.dividends if d.date < end],
        )
        years = compute_years(year_inputs(upto, report.instruments), report.prior)
        this_year = next((r for r in years if r.year == y), None)
        in_month = [d for d in report.disposals if month_key(d.date) == m]
        divs = [d for d in report.dividends if month_key(d.date) == m]
        out.append(
            MonthTax(
                month=m,
                gains=sum(d.taxable for d in in_month),
                dividends=sum(d.gross - d.fees for d in divs),
                withholding=sum(d.withholding for d in divs),
                ytd_base_items=(this_year.gains + this_year.dividends) if this_year else 0.0,
                ytd_tax=this_year.tax if this_year else 0.0,
            )
        )
    return out
