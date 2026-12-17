"""Tablas de la base de datos.

- Compartidas por todos los usuarios: instruments, prices.
- De cada usuario: portfolios (y sus transactions y target_allocations), watchlist.
Las posiciones (lo que tienes) no se guardan: se calculan a partir de transactions.
"""

import enum
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class InstrumentType(enum.StrEnum):
    FUND = "fund"  # fondo de inversión
    ETF = "etf"
    STOCK = "stock"  # acción
    INDEX = "index"  # índice bursátil (no se puede comprar; sirve para estudiar la historia)


class PortfolioKind(enum.StrEnum):
    REAL = "real"
    PRACTICE = "practice"  # cartera de práctica, con dinero ficticio


class TransactionType(enum.StrEnum):
    BUY = "buy"
    SELL = "sell"
    # Dividendo: quantity = participaciones con derecho, price = importe por participación.
    DIVIDEND = "dividend"
    # Traspaso entre fondos (no tributa): una salida y una entrada con el mismo transfer_group.
    TRANSFER_OUT = "transfer_out"
    TRANSFER_IN = "transfer_in"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str | None] = mapped_column(String(255), unique=True)
    base_currency: Mapped[str] = mapped_column(String(3), default="EUR")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Huella de la contraseña (scrypt). Nunca se guarda la contraseña en sí.
    password_hash: Mapped[str | None] = mapped_column(String(300))
    # Identificador de la cuenta de Google (si entra con Google). No es secreto.
    google_sub: Mapped[str | None] = mapped_column(String(64), unique=True)
    # Avisos en el móvil con ntfy: canal secreto al que se suscribe el móvil (None = apagado)
    # y gravedad mínima que se envía ("info", "aviso" o "grave").
    notify_topic: Mapped[str | None] = mapped_column(String(64))
    notify_min_severity: Mapped[str] = mapped_column(
        String(10), default="info", server_default="info"
    )

    portfolios: Mapped[list["Portfolio"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Instrument(Base):
    __tablename__ = "instruments"

    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[InstrumentType] = mapped_column(
        Enum(InstrumentType, name="instrument_type", values_callable=lambda e: [m.value for m in e])
    )
    # Opcional: la fuente de datos no siempre lo da (p. ej. en acciones).
    isin: Mapped[str | None] = mapped_column(String(12), unique=True)
    # Identificador mundial de entidades legales: enlaza con los informes oficiales (ESEF).
    lei: Mapped[str | None] = mapped_column(String(20), unique=True)
    # De dónde salen los precios y con qué código los encuentra (p. ej. "yahoo" + "AMP.MC").
    data_source: Mapped[str] = mapped_column(String(20), default="yahoo")
    ticker: Mapped[str] = mapped_column(String(32))
    name: Mapped[str] = mapped_column(String(200))
    currency: Mapped[str] = mapped_column(String(3), default="EUR")
    market: Mapped[str | None] = mapped_column(String(50))
    manager: Mapped[str | None] = mapped_column(String(100))  # gestora (fondos/ETFs)
    sector: Mapped[str | None] = mapped_column(String(100))  # acciones
    expense_ratio: Mapped[Decimal | None] = mapped_column(Numeric(6, 4))  # comisión anual en %
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint("char_length(isin) = 12", name="isin_length"),
        UniqueConstraint("data_source", "ticker", name="ticker_per_source"),
    )


class Price(Base):
    """Precio de cierre (o valor liquidativo, en fondos) de un instrumento en un día."""

    __tablename__ = "prices"

    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), primary_key=True
    )
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    close: Mapped[Decimal] = mapped_column(Numeric(18, 6))
    # Precio ajustado por dividendos y splits: sirve para calcular la rentabilidad total.
    adj_close: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))

    __table_args__ = (CheckConstraint("close > 0", name="close_positive"),)


class IngestionStatus(enum.StrEnum):
    OK = "ok"
    WARNING = "warning"  # se guardó, pero con avisos de calidad
    ERROR = "error"


class PriceIngestion(Base):
    """Registro de cada carga de datos (precios o fundamentales): qué se descargó y qué falló."""

    __tablename__ = "price_ingestions"

    id: Mapped[int] = mapped_column(primary_key=True)
    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), index=True
    )
    # Qué se cargó: "prices" o "fundamentals".
    kind: Mapped[str] = mapped_column(String(20), default="prices", server_default="prices")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[IngestionStatus] = mapped_column(
        Enum(
            IngestionStatus, name="ingestion_status", values_callable=lambda e: [m.value for m in e]
        )
    )
    rows_saved: Mapped[int] = mapped_column(default=0)
    message: Mapped[str | None] = mapped_column(Text)


class Portfolio(Base):
    __tablename__ = "portfolios"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    broker: Mapped[str | None] = mapped_column(String(100))
    kind: Mapped[PortfolioKind] = mapped_column(
        Enum(PortfolioKind, name="portfolio_kind", values_callable=lambda e: [m.value for m in e]),
        default=PortfolioKind.REAL,
        server_default=PortfolioKind.REAL.value,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped[User] = relationship(back_populates="portfolios")
    transactions: Mapped[list["Transaction"]] = relationship(
        back_populates="portfolio", cascade="all, delete-orphan"
    )
    target_allocations: Mapped[list["TargetAllocation"]] = relationship(
        cascade="all, delete-orphan"
    )

    __table_args__ = (UniqueConstraint("user_id", "name", name="portfolio_name_per_user"),)


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(
        ForeignKey("portfolios.id", ondelete="CASCADE"), index=True
    )
    # RESTRICT: no se puede borrar un instrumento que aparece en operaciones.
    instrument_id: Mapped[int] = mapped_column(ForeignKey("instruments.id", ondelete="RESTRICT"))
    type: Mapped[TransactionType] = mapped_column(
        Enum(
            TransactionType, name="transaction_type", values_callable=lambda e: [m.value for m in e]
        )
    )
    date: Mapped[date] = mapped_column(Date)
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 6))
    price: Mapped[Decimal] = mapped_column(Numeric(18, 6))
    fees: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    # Retención de Hacienda en dividendos (en la moneda del instrumento).
    withholding: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0"), server_default="0"
    )
    transfer_group: Mapped[int | None] = mapped_column(index=True)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    portfolio: Mapped[Portfolio] = relationship(back_populates="transactions")
    instrument: Mapped[Instrument] = relationship()

    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("price >= 0", name="price_not_negative"),
        CheckConstraint("fees >= 0", name="fees_not_negative"),
        CheckConstraint("withholding >= 0", name="withholding_not_negative"),
    )


class TargetAllocation(Base):
    """Porcentaje objetivo de cada instrumento dentro de una cartera."""

    __tablename__ = "target_allocations"

    portfolio_id: Mapped[int] = mapped_column(
        ForeignKey("portfolios.id", ondelete="CASCADE"), primary_key=True
    )
    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="RESTRICT"), primary_key=True
    )
    percent: Mapped[Decimal] = mapped_column(Numeric(5, 2))

    __table_args__ = (CheckConstraint("percent > 0 AND percent <= 100", name="percent_range"),)


class WatchlistItem(Base):
    """Instrumentos que un usuario sigue aunque no los tenga."""

    __tablename__ = "watchlist"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), primary_key=True
    )
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Scenario(Base):
    """Un escenario propio («narrativa»): tus supuestos sobre una empresa y el valor que salen.

    Con ventas que crecen `revenue_growth` al año durante `years` años, un margen neto final de
    `net_margin` y un PER de salida de `exit_pe`, se calcula cuánto valdría la acción entonces y
    cuánto vale hoy (descontando al `discount_rate`). Se guardan los datos de partida para
    comparar después el escenario con lo que pasa de verdad.
    """

    __tablename__ = "scenarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    note: Mapped[str | None] = mapped_column(String(2000))  # tu tesis, en tus palabras
    revenue_growth: Mapped[Decimal] = mapped_column(Numeric(8, 4))
    net_margin: Mapped[Decimal] = mapped_column(Numeric(8, 4))
    exit_pe: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    years: Mapped[int] = mapped_column(default=5)
    discount_rate: Mapped[Decimal] = mapped_column(Numeric(6, 4))
    # Punto de partida (en la moneda de la cotización)
    base_price: Mapped[Decimal] = mapped_column(Numeric(20, 6))
    base_revenue: Mapped[Decimal] = mapped_column(Numeric(24, 2))
    base_shares: Mapped[Decimal] = mapped_column(Numeric(24, 2))
    base_period: Mapped[date | None] = mapped_column(Date)  # último ejercicio conocido
    currency: Mapped[str] = mapped_column(String(3))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ---------------------------------------------------------------------------
# Análisis: universo de empresas y datos fundamentales
# ---------------------------------------------------------------------------


class UniverseMember(Base):
    """Pertenencia de un instrumento a un universo de análisis (p. ej. "es" = bolsa española)."""

    __tablename__ = "universe_members"

    universe: Mapped[str] = mapped_column(String(30), primary_key=True)
    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), primary_key=True
    )
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CompanyProfile(Base):
    __tablename__ = "company_profiles"

    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), primary_key=True
    )
    sector: Mapped[str | None] = mapped_column(String(100))
    industry: Mapped[str | None] = mapped_column(String(150))
    country: Mapped[str | None] = mapped_column(String(80))
    employees: Mapped[int | None]
    website: Mapped[str | None] = mapped_column(String(255))
    summary: Mapped[str | None] = mapped_column(Text)
    financial_currency: Mapped[str | None] = mapped_column(String(3))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class PeriodType(enum.StrEnum):
    ANNUAL = "annual"
    QUARTERLY = "quarterly"


class Statement(enum.StrEnum):
    INCOME = "income"  # cuenta de resultados
    BALANCE = "balance"  # balance
    CASHFLOW = "cashflow"  # flujo de caja


class FinancialItem(Base):
    """Una partida de las cuentas de una empresa (p. ej. "Total Revenue" de 2025).

    Formato "largo": una fila por partida. Así caben todas las partidas que dé la fuente sin
    tener que cambiar la tabla, y con SQL se pueden pivotar a columnas cuando haga falta.
    """

    __tablename__ = "financial_items"

    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), primary_key=True
    )
    source: Mapped[str] = mapped_column(String(20), primary_key=True)
    statement: Mapped[Statement] = mapped_column(
        Enum(Statement, name="statement", values_callable=lambda e: [m.value for m in e]),
        primary_key=True,
    )
    period_type: Mapped[PeriodType] = mapped_column(
        Enum(PeriodType, name="period_type", values_callable=lambda e: [m.value for m in e]),
        primary_key=True,
    )
    period_end: Mapped[date] = mapped_column(Date, primary_key=True)
    item: Mapped[str] = mapped_column(String(120), primary_key=True)
    value: Mapped[Decimal] = mapped_column(Numeric(24, 4))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MarketSnapshot(Base):
    """Foto diaria de la valoración de mercado y de la opinión de los analistas.

    Guardar una foto cada día permite ver después cómo cambian los precios objetivo y las
    recomendaciones (casi ninguna web gratuita guarda ese histórico).
    """

    __tablename__ = "market_snapshots"

    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), primary_key=True
    )
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    source: Mapped[str] = mapped_column(String(20), primary_key=True)

    price: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    market_cap: Mapped[Decimal | None] = mapped_column(Numeric(20, 2))
    enterprise_value: Mapped[Decimal | None] = mapped_column(Numeric(20, 2))
    shares_outstanding: Mapped[Decimal | None] = mapped_column(Numeric(20, 2))
    trailing_pe: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    forward_pe: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    price_to_book: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    ev_to_ebitda: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    dividend_rate: Mapped[Decimal | None] = mapped_column(Numeric(14, 6))  # € por acción al año
    # Lo pagado en los últimos 12 meses: si coincide con el anterior, el dato es fiable.
    trailing_dividend_rate: Mapped[Decimal | None] = mapped_column(Numeric(14, 6))
    beta: Mapped[Decimal | None] = mapped_column(Numeric(10, 4))

    analyst_count: Mapped[int | None]
    target_mean: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    target_median: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    target_high: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    target_low: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    # 1 = compra fuerte ... 5 = venta fuerte
    recommendation_mean: Mapped[Decimal | None] = mapped_column(Numeric(6, 3))
    strong_buy: Mapped[int | None]
    buy: Mapped[int | None]
    hold: Mapped[int | None]
    sell: Mapped[int | None]
    strong_sell: Mapped[int | None]

    # Cifras que publica el proveedor de datos (últimos 12 meses), para contrastarlas con las
    # que calculamos nosotros a partir de las cuentas anuales.
    reported_revenue: Mapped[Decimal | None] = mapped_column(Numeric(24, 2))
    reported_ebitda: Mapped[Decimal | None] = mapped_column(Numeric(24, 2))
    reported_net_margin: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
    reported_operating_margin: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
    reported_roe: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
    reported_debt_to_equity: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))  # en %
    reported_total_debt: Mapped[Decimal | None] = mapped_column(Numeric(24, 2))
    reported_total_cash: Mapped[Decimal | None] = mapped_column(Numeric(24, 2))
    reported_free_cashflow: Mapped[Decimal | None] = mapped_column(Numeric(24, 2))
    reported_revenue_growth: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
    # Calendario: próxima presentación de resultados y próxima fecha sin derecho a dividendo.
    next_earnings: Mapped[date | None] = mapped_column(Date, nullable=True)
    ex_dividend_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class AnalystEstimate(Base):
    """Lo que esperan los analistas (beneficio por acción y ventas) para un periodo, guardado
    cada día: así se ve si van subiendo o bajando sus previsiones (las «revisiones»).

    periodo: "0q" (trimestre actual), "+1q", "0y" (este ejercicio), "+1y" (el siguiente).
    """

    __tablename__ = "analyst_estimates"

    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), primary_key=True
    )
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    period: Mapped[str] = mapped_column(String(4), primary_key=True)
    currency: Mapped[str | None] = mapped_column(String(3))
    analysts: Mapped[int | None]
    eps_avg: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    eps_low: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    eps_high: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    eps_growth: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
    revenue_avg: Mapped[Decimal | None] = mapped_column(Numeric(24, 2))
    revenue_growth: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
    # La misma estimación de beneficio hace 7, 30, 60 y 90 días (según la fuente).
    eps_7d: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    eps_30d: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    eps_60d: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    eps_90d: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    # Cuántos analistas la han subido o bajado.
    up_7d: Mapped[int | None]
    up_30d: Mapped[int | None]
    down_7d: Mapped[int | None]
    down_30d: Mapped[int | None]


class InsiderTrade(Base):
    """Compra o venta de acciones de la propia empresa por un directivo o consejero.

    kind: "compra", "venta", "recompra" (la empresa compra sus propias acciones) u "otra"
    (regalos, opciones, herencias…). Las compras de directivos son la señal más útil: venden
    por muchos motivos, pero compran por uno.
    """

    __tablename__ = "insider_trades"
    __table_args__ = (UniqueConstraint("instrument_id", "key", name="insider_trade_once"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), index=True
    )
    key: Mapped[str] = mapped_column(String(64))  # huella de la operación (no repetirla)
    date: Mapped[date] = mapped_column(Date, index=True)
    insider: Mapped[str] = mapped_column(String(200))
    position: Mapped[str | None] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(20))
    shares: Mapped[Decimal | None] = mapped_column(Numeric(20, 2))
    value: Mapped[Decimal | None] = mapped_column(Numeric(20, 2))
    text: Mapped[str | None] = mapped_column(String(300))


class MacroObservation(Base):
    """Un dato de economía o de mercados: tipos del BCE y de la Fed, inflación, bonos, paro,
    índices, divisas y materias primas (panel macro). `series` es la clave de app/macro.SERIES."""

    __tablename__ = "macro_observations"

    series: Mapped[str] = mapped_column(String(40), primary_key=True)
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    value: Mapped[Decimal] = mapped_column(Numeric(20, 6))


class WealthItem(Base):
    """Algo que tienes o debes fuera de las carteras: cuentas, casa, coche, hipoteca, préstamos…

    `value` siempre en positivo; si es deuda o no lo decide `kind` (ver app/wealth.KINDS).
    """

    __tablename__ = "wealth_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(100))
    value: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    note: Mapped[str | None] = mapped_column(String(300))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class WealthSnapshot(Base):
    """Foto diaria del patrimonio, para ver cómo evoluciona."""

    __tablename__ = "wealth_snapshots"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    investments: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    assets: Mapped[Decimal] = mapped_column(Numeric(14, 2))  # otros bienes (cuentas incluidas)
    debts: Mapped[Decimal] = mapped_column(Numeric(14, 2))


class SavedScreen(Base):
    """Un filtro guardado del buscador de empresas (y si avisa cuando entra una empresa nueva).

    rules: [{"field": "metrics.pe", "op": "lte", "value": 15}, ...] (ver app/screens.py).
    matches: las empresas que lo cumplían la última vez (None = aún no se ha revisado).
    """

    __tablename__ = "saved_screens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    universe: Mapped[str] = mapped_column(String(10))
    rules: Mapped[list] = mapped_column(JSONB)
    alert: Mapped[bool] = mapped_column(default=True)
    matches: Mapped[list | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class StrategyRebalance(Base):
    """Compra mensual de una estrategia en directo: qué empresas tocó comprar y a qué precio.

    holdings: [{"id", "name", "ticker", "price"}] a partes iguales. Con los precios de después
    se calcula lo que habría hecho la cartera (app/strategies.py).
    """

    __tablename__ = "strategy_rebalances"

    strategy: Mapped[str] = mapped_column(String(40), primary_key=True)
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    holdings: Mapped[list] = mapped_column(JSONB)


class CategoryValuation(Base):
    """Valoración diaria de cada categoría de fondo (la del índice que copian): PER y dividendo.

    source: "proxy:SPY" (ETF de EE. UU. del mismo índice) o "aleph:us" (calculado con las
    empresas que analiza Aleph).
    """

    __tablename__ = "category_valuations"

    category: Mapped[str] = mapped_column(String(40), primary_key=True)
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    pe: Mapped[Decimal | None] = mapped_column(Numeric(10, 3))
    dividend_yield: Mapped[Decimal | None] = mapped_column(Numeric(8, 5))
    source: Mapped[str] = mapped_column(String(40))


class PageVisit(Base):
    """Cuántas veces abre cada usuario cada sección, por día (para saber qué se usa de verdad).
    Solo se guarda aquí, en el PC: no sale a ningún sitio."""

    __tablename__ = "page_visits"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    page: Mapped[str] = mapped_column(String(40), primary_key=True)
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    count: Mapped[int] = mapped_column(default=1)


class FxRate(Base):
    """Tipo de cambio diario: cuántos euros vale una unidad de `currency`."""

    __tablename__ = "fx_rates"

    currency: Mapped[str] = mapped_column(String(3), primary_key=True)
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    eur_per_unit: Mapped[Decimal] = mapped_column(Numeric(20, 10))


class EsefFiling(Base):
    """Informe anual oficial (formato ESEF) ya procesado, para no volver a descargarlo."""

    __tablename__ = "esef_filings"

    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), primary_key=True
    )
    period_end: Mapped[date] = mapped_column(Date, primary_key=True)
    url: Mapped[str] = mapped_column(String(300))
    facts_saved: Mapped[int] = mapped_column(default=0)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ---------------------------------------------------------------------------
# Fondos y ETFs
# ---------------------------------------------------------------------------


class FundProfile(Base):
    """Datos de un fondo o ETF: categoría, índice de referencia, comisión y composición."""

    __tablename__ = "fund_profiles"

    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), primary_key=True
    )
    category: Mapped[str] = mapped_column(String(50))  # p. ej. "global", "sp500"
    # ETF que copia el mismo índice (o uno muy parecido), para medir el coste real del fondo.
    benchmark_id: Mapped[int | None] = mapped_column(
        ForeignKey("instruments.id", ondelete="SET NULL")
    )
    index_name: Mapped[str | None] = mapped_column(String(120))
    family: Mapped[str | None] = mapped_column(String(150))
    inception: Mapped[date | None] = mapped_column(Date)
    # Comisión anual (TER) en %: de la fuente (ETFs) o introducida a mano desde el folleto.
    expense_ratio: Mapped[Decimal | None] = mapped_column(Numeric(6, 4))
    expense_ratio_source: Mapped[str | None] = mapped_column(String(200))
    total_assets_m: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))  # en millones
    morningstar_rating: Mapped[int | None]
    asset_classes: Mapped[dict | None] = mapped_column(JSONB)
    sectors: Mapped[dict | None] = mapped_column(JSONB)
    top_holdings: Mapped[list | None] = mapped_column(JSONB)
    # Comprobación con OpenFIGI: nombre oficial del ISIN y si cuadra con lo que da Yahoo.
    official_name: Mapped[str | None] = mapped_column(String(200))
    identity: Mapped[str | None] = mapped_column(
        String(10)
    )  # "ok", "dudoso" o None (sin comprobar)
    identity_note: Mapped[str | None] = mapped_column(String(400))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class MacroRate(Base):
    """Series de tipos de interés (p. ej. la facilidad de depósito del BCE), en %."""

    __tablename__ = "macro_rates"

    series: Mapped[str] = mapped_column(String(40), primary_key=True)
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    value: Mapped[Decimal] = mapped_column(Numeric(10, 4))


# ---------------------------------------------------------------------------
# Noticias
# ---------------------------------------------------------------------------


class NewsItem(Base):
    """Un titular de noticia sobre un instrumento (de Google News, por ahora)."""

    __tablename__ = "news_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), index=True
    )
    url: Mapped[str] = mapped_column(String(1000), unique=True)
    title: Mapped[str] = mapped_column(String(500))
    source_name: Mapped[str | None] = mapped_column(String(150))
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class NewsAnalysis(Base):
    """Lo que la IA local ha deducido de un titular."""

    __tablename__ = "news_analysis"

    news_id: Mapped[int] = mapped_column(
        ForeignKey("news_items.id", ondelete="CASCADE"), primary_key=True
    )
    model: Mapped[str] = mapped_column(String(60))
    relevant: Mapped[bool]  # ¿habla de verdad de la empresa?
    sentiment: Mapped[Decimal] = mapped_column(Numeric(4, 2))  # de -1 (muy negativa) a 1
    topic: Mapped[str] = mapped_column(String(40))
    summary: Mapped[str | None] = mapped_column(Text)  # una frase en castellano
    analyzed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


# ---------------------------------------------------------------------------
# Alertas
# ---------------------------------------------------------------------------


class Alert(Base):
    """Un aviso para el usuario (caída fuerte, señal de riesgo, noticia negativa...)."""

    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    instrument_id: Mapped[int | None] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE")
    )
    kind: Mapped[str] = mapped_column(String(30))  # "caida_dia", "caida_maximo", "analistas"...
    severity: Mapped[str] = mapped_column(String(10))  # "info", "aviso", "grave"
    title: Mapped[str] = mapped_column(String(300))
    detail: Mapped[str | None] = mapped_column(Text)
    # Evita repetir el mismo aviso: p. ej. "caida_dia:35:2026-12-08"
    dedupe_key: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (UniqueConstraint("user_id", "dedupe_key", name="alert_once"),)


class AuthSession(Base):
    """Sesión iniciada. La cookie lleva una clave aleatoria; aquí solo se guarda su huella."""

    __tablename__ = "auth_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


# ---------- Gastos ----------


class CategoryKind(enum.StrEnum):
    EXPENSE = "expense"
    INCOME = "income"
    # Dinero que se mueve entre cuentas propias o hacia inversiones: ni gasto ni ingreso.
    TRANSFER = "transfer"


class ExpenseCategory(Base):
    __tablename__ = "expense_categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(60))
    kind: Mapped[CategoryKind] = mapped_column(
        Enum(CategoryKind, name="category_kind", values_callable=lambda e: [m.value for m in e])
    )
    monthly_budget: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))

    __table_args__ = (UniqueConstraint("user_id", "name", name="category_name_per_user"),)


class CashMovement(Base):
    """Un movimiento de la cuenta del banco (o apuntado a mano). Gasto = importe negativo."""

    __tablename__ = "cash_movements"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    date: Mapped[date] = mapped_column(Date)
    description: Mapped[str] = mapped_column(Text)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    account: Mapped[str | None] = mapped_column(String(60))
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("expense_categories.id", ondelete="SET NULL"), index=True
    )
    # Quién eligió la categoría: "user", "rule", "keyword" o "ai".
    categorized_by: Mapped[str | None] = mapped_column(String(10))
    # Huella para no importar dos veces el mismo movimiento.
    fingerprint: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    category: Mapped[ExpenseCategory | None] = relationship()

    __table_args__ = (
        UniqueConstraint("user_id", "fingerprint", name="movement_once"),
        Index("ix_cash_movements_user_date", "user_id", "date"),
    )


class CategoryRule(Base):
    """Regla aprendida: los movimientos cuyo concepto contiene `pattern` van a esa categoría."""

    __tablename__ = "category_rules"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    pattern: Mapped[str] = mapped_column(String(100))
    category_id: Mapped[int] = mapped_column(
        ForeignKey("expense_categories.id", ondelete="CASCADE")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (UniqueConstraint("user_id", "pattern", name="rule_pattern_per_user"),)


class PriorLoss(Base):
    """Pérdidas de años anteriores a la app que aún quedan por compensar (las dice la casilla
    «pendiente de compensar» de la última declaración de la renta)."""

    __tablename__ = "prior_losses"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    year: Mapped[int]  # año en que se generó la pérdida
    bucket: Mapped[str] = mapped_column(String(3))  # "gp" (ventas) o "rcm" (dividendos)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))  # lo que queda pendiente

    __table_args__ = (
        UniqueConstraint("user_id", "year", "bucket", name="prior_loss_once"),
        CheckConstraint("amount > 0", name="prior_loss_positive"),
        CheckConstraint("bucket in ('gp', 'rcm')", name="prior_loss_bucket"),
    )


class SavingsGoal(Base):
    """Objetivo de ahorro: una cantidad para una fecha (p. ej. 20.000 € en 2030)."""

    __tablename__ = "savings_goals"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    target_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    target_date: Mapped[date] = mapped_column(Date)
    # Cartera que cuenta para el objetivo (vacío = todas las carteras reales).
    portfolio_id: Mapped[int | None] = mapped_column(
        ForeignKey("portfolios.id", ondelete="SET NULL")
    )
    # Aportación mensual prevista (vacío = la media de lo aportado los últimos 6 meses).
    monthly_plan: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    expected_return: Mapped[Decimal] = mapped_column(
        Numeric(5, 4), default=Decimal("0.05"), server_default="0.05"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (CheckConstraint("target_amount > 0", name="goal_amount_positive"),)


class BankConnection(Base):
    """Permiso de solo lectura a las cuentas de un banco (PSD2, vía Enable Banking)."""

    __tablename__ = "bank_connections"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    bank: Mapped[str] = mapped_column(String(120))
    country: Mapped[str] = mapped_column(String(2), default="ES")
    # Mientras se autoriza en la web del banco: clave aleatoria para reconocer la vuelta.
    state: Mapped[str | None] = mapped_column(String(64), unique=True)
    session_id: Mapped[str | None] = mapped_column(String(100))
    accounts: Mapped[list | None] = mapped_column(JSONB)  # [{uid, name, iban}]
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_sync: Mapped[date | None] = mapped_column(Date)
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ImportedFile(Base):
    """Archivos de la carpeta vigilada que ya se han importado (para no repetirlos)."""

    __tablename__ = "imported_files"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    fingerprint: Mapped[str] = mapped_column(String(64))  # huella del contenido
    name: Mapped[str] = mapped_column(String(300))
    kind: Mapped[str] = mapped_column(String(20))  # "inversiones", "banco" o "desconocido"
    created: Mapped[int] = mapped_column(default=0)  # movimientos u operaciones nuevas
    message: Mapped[str | None] = mapped_column(Text)
    imported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (UniqueConstraint("user_id", "fingerprint", name="file_once"),)
