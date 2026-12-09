"""Datos inventados para la demo pública (y para probar la app sin tocar datos reales).

Todo lo que crea es ficticio: los "fondos" llevan "(demo)" en el nombre y sus precios son un
paseo aleatorio con una semilla fija (siempre salen iguales). No se descarga nada.
"""

import math
import random
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.auth import DEMO_EMAIL
from app.expenses import service as expenses
from app.expenses.bank import BankRow, fingerprint
from app.models import (
    ExpenseCategory,
    Instrument,
    InstrumentType,
    Portfolio,
    PortfolioKind,
    Price,
    TargetAllocation,
    Transaction,
    TransactionType,
    User,
    WatchlistItem,
)

START = date(2021, 1, 4)

# (ticker, nombre, tipo, precio inicial, rentabilidad anual, volatilidad anual)
INSTRUMENTS = [
    ("DEMO-GLOBAL", "Fondo Indexado Mundial (demo)", InstrumentType.FUND, 10.0, 0.08, 0.15),
    ("DEMO-EMERG", "Fondo Indexado Emergentes (demo)", InstrumentType.FUND, 10.0, 0.05, 0.19),
    ("DEMO-BONOS", "Fondo Indexado Bonos (demo)", InstrumentType.FUND, 10.0, 0.02, 0.04),
    ("DEMO-SP500", "ETF S&P 500 (demo)", InstrumentType.ETF, 50.0, 0.10, 0.17),
    ("DEMO-ACME", "Acme Ibérica SA (demo)", InstrumentType.STOCK, 8.0, 0.03, 0.30),
]


def business_days(start: date, end: date) -> list[date]:
    days, d = [], start
    while d <= end:
        if d.weekday() < 5:
            days.append(d)
        d += timedelta(days=1)
    return days


def _prices(rng: random.Random, days: list[date], p0: float, mu: float, sigma: float):
    dt = 1 / 252
    price, out = p0, []
    for d in days:
        price *= math.exp((mu - sigma**2 / 2) * dt + sigma * math.sqrt(dt) * rng.gauss(0, 1))
        out.append((d, round(price, 4)))
    return out


def seed(session: Session, today: date | None = None) -> User:
    """Borra la demo anterior (si la hay) y la vuelve a crear."""
    today = today or date.today()
    rng = random.Random(2026)
    old = session.scalar(select(User).where(User.email == DEMO_EMAIL))
    if old:
        session.delete(old)  # en cascada: carteras, gastos, alertas...
        session.flush()

    days = business_days(START, today)
    insts: dict[str, Instrument] = {}
    closes: dict[str, dict[date, float]] = {}
    for ticker, name, type_, p0, mu, sigma in INSTRUMENTS:
        inst = session.scalar(select(Instrument).where(Instrument.ticker == ticker))
        if inst is None:
            inst = Instrument(
                type=type_, ticker=ticker, name=name, data_source="demo", currency="EUR"
            )
            session.add(inst)
            session.flush()
        if ticker == "DEMO-ACME":
            inst.isin = "ES0000DEMO01"  # empresa "española": la retención se descuenta entera
        session.execute(delete(Price).where(Price.instrument_id == inst.id))
        series = _prices(rng, days, p0, mu, sigma)
        if ticker == "DEMO-ACME":
            # Una caída a principios de 2024: la venta con pérdidas enseña la regla de los 2 meses.
            dip = date(2024, 3, 1)
            series = [
                (d, round(c * (1 - 0.4 * math.exp(-(((d - dip).days / 90) ** 2))), 4))
                for d, c in series
            ]
        session.add_all(
            Price(instrument_id=inst.id, date=d, close=Decimal(str(c)), adj_close=Decimal(str(c)))
            for d, c in series
        )
        insts[ticker], closes[ticker] = inst, dict(series)

    user = User(name="Demo", email=DEMO_EMAIL)
    session.add(user)
    session.flush()

    def close(ticker: str, d: date) -> tuple[date, float]:
        while d not in closes[ticker]:  # fines de semana: el siguiente día hábil
            d += timedelta(days=1)
        return d, closes[ticker][d]

    real = Portfolio(user_id=user.id, name="Mi cartera", broker="MyInvestor (demo)")
    practice = Portfolio(user_id=user.id, name="Práctica", kind=PortfolioKind.PRACTICE)
    session.add_all([real, practice])
    session.flush()

    def tx(p: Portfolio, ticker: str, type_: TransactionType, d: date, amount: float = 0.0,
           qty: float | None = None, fees: float = 0.0, **extra) -> Transaction:  # fmt: skip
        d, price = close(ticker, d)
        quantity = qty if qty is not None else round(amount / price, 6)
        t = Transaction(
            portfolio_id=p.id, instrument_id=insts[ticker].id, type=type_, date=d,
            quantity=Decimal(str(quantity)), price=Decimal(str(price)),
            fees=Decimal(str(fees)), **extra,
        )  # fmt: skip
        session.add(t)
        return t

    # Aportación mensual a los fondos desde 2022 (lo típico en un indexado).
    month = date(2022, 1, 5)
    while month <= today - timedelta(days=5):
        tx(real, "DEMO-GLOBAL", TransactionType.BUY, month, 250)
        tx(real, "DEMO-EMERG", TransactionType.BUY, month, 50)
        if month.month in (1, 4, 7, 10):
            tx(real, "DEMO-BONOS", TransactionType.BUY, month, 150)
        month = date(month.year + (month.month == 12), month.month % 12 + 1, 5)

    # Un ETF comprado en 2022 y vendido en parte con ganancias.
    tx(real, "DEMO-SP500", TransactionType.BUY, date(2022, 3, 10), 2000, fees=2)
    tx(real, "DEMO-SP500", TransactionType.SELL, date(2025, 6, 16), qty=15, fees=2)
    # Una acción vendida con pérdidas y recomprada al mes: la regla de los dos meses.
    tx(real, "DEMO-ACME", TransactionType.BUY, date(2023, 2, 1), qty=150, fees=3)
    tx(real, "DEMO-ACME", TransactionType.SELL, date(2024, 3, 4), qty=150, fees=3)
    tx(real, "DEMO-ACME", TransactionType.BUY, date(2024, 4, 2), qty=100, fees=3)
    for year in (2024, 2025):
        tx(real, "DEMO-ACME", TransactionType.DIVIDEND, date(year, 7, 1), qty=100,
           withholding=Decimal("5.70"))  # fmt: skip
    # Traspaso de emergentes a bonos (sin pasar por Hacienda).
    session.flush()
    out = tx(real, "DEMO-EMERG", TransactionType.TRANSFER_OUT, date(2025, 9, 15), qty=60)
    session.flush()
    out.transfer_group = out.id
    d_out, value = out.date, float(out.quantity * out.price)
    _, bond_price = close("DEMO-BONOS", d_out)
    tx(real, "DEMO-BONOS", TransactionType.TRANSFER_IN, d_out, qty=round(value / bond_price, 6),
       transfer_group=out.id)  # fmt: skip
    # En un dividendo el precio es lo cobrado por acción (0,30 €), no la cotización.
    session.flush()
    for t in session.scalars(
        select(Transaction).where(
            Transaction.portfolio_id == real.id, Transaction.type == TransactionType.DIVIDEND
        )
    ):
        t.price = Decimal("0.30")

    tx(practice, "DEMO-SP500", TransactionType.BUY, date(2024, 1, 8), 1000)
    tx(practice, "DEMO-ACME", TransactionType.BUY, date(2024, 6, 3), 500)

    for ticker, pct in (("DEMO-GLOBAL", 70), ("DEMO-EMERG", 15), ("DEMO-BONOS", 15)):
        session.add(
            TargetAllocation(portfolio_id=real.id, instrument_id=insts[ticker].id, percent=pct)
        )
    session.add(WatchlistItem(user_id=user.id, instrument_id=insts["DEMO-ACME"].id))
    session.flush()

    _seed_expenses(session, user, rng, today)
    session.commit()
    return user


def _seed_expenses(session: Session, user: User, rng: random.Random, today: date) -> None:
    rows: list[tuple[date, str, float]] = []
    month = date(today.year - 1, today.month, 1)
    shops = ["MERCADONA", "LIDL", "CONSUM", "CARREFOUR EXPRESS"]
    places = ["BAR LA PLAZA", "TELEPIZZA", "GLOVO", "RESTAURANTE EL PUERTO", "STARBUCKS"]
    while month <= today:

        def on(day: int, month: date = month) -> date:
            return month.replace(day=min(day, 28))

        rows += [
            (on(28), "NOMINA EMPRESA DEMO SL", 1650.0),
            (on(1), "RECIBO ALQUILER PISO", -450.0),
            (on(3), "RECIBO IBERDROLA CLIENTES", -round(rng.uniform(35, 70), 2)),
            (on(4), "RECIBO DIGI SPAIN TELECOM", -20.0),
            (on(6), "SPOTIFY P1234", -10.99),
            (on(7), "NETFLIX.COM", -12.99),
            (on(5), "TRANSFERENCIA A MYINVESTOR", -300.0),
            (on(10), "COMPRA TARJ. TMB METRO BARCELONA", -22.80),
            (on(20), "BIZUM ENVIADO A LAURA", -round(rng.uniform(10, 30), 2)),
        ]
        for i in range(rng.randint(5, 8)):
            rows.append(
                (on(2 + i * 3), f"COMPRA TARJ. {rng.choice(shops)}", -round(rng.uniform(15, 70), 2))
            )
        for i in range(rng.randint(2, 5)):
            rows.append(
                (on(4 + i * 5), f"PAGO {rng.choice(places)}", -round(rng.uniform(8, 45), 2))
            )
        if rng.random() < 0.5:
            rows.append((on(15), "AMAZON EU SARL", -round(rng.uniform(15, 90), 2)))
        if rng.random() < 0.3:
            rows.append((on(18), "FARMACIA CENTRAL", -round(rng.uniform(5, 25), 2)))
        month = date(month.year + (month.month == 12), month.month % 12 + 1, 1)

    bank_rows = []
    seen: dict[tuple, int] = {}
    for d, desc, amount in rows:
        if d > today:
            continue
        n = seen.get((d, desc, amount), 0)
        seen[(d, desc, amount)] = n + 1
        bank_rows.append(BankRow(d, desc, amount, fingerprint(d, amount, desc, n)))
    expenses.import_movements(session, user.id, bank_rows, "Cuenta demo")
    for cat in session.scalars(select(ExpenseCategory).where(ExpenseCategory.user_id == user.id)):
        if cat.name == "Supermercado":
            cat.monthly_budget = Decimal("280")
        elif cat.name == "Restaurantes":
            cat.monthly_budget = Decimal("100")
