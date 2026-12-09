"""Cálculos de cartera como funciones puras (sin base de datos), fáciles de probar.

Convenciones:
- Flujo de dinero desde el punto de vista del inversor: comprar es dinero que sale (negativo);
  vender o cobrar un dividendo es dinero que entra (positivo).
- Aportación neta = lo que el inversor ha metido en la cartera (lo contrario del flujo).
- Coste medio: el coste de lo vendido es el precio medio de compra. (La fiscalidad española usa
  FIFO; se calcula aparte, en app/tax.)
- Traspaso entre fondos: aquí se trata como una venta del fondo de origen y una compra del de
  destino (la rentabilidad es la misma); el diferimiento fiscal solo importa en app/tax.
"""

from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from app.models import TransactionType

EPS = 1e-9

# Operaciones que suman o restan participaciones.
ADDS = (TransactionType.BUY, TransactionType.TRANSFER_IN)
REMOVES = (TransactionType.SELL, TransactionType.TRANSFER_OUT)


@dataclass(frozen=True)
class Tx:
    date: date
    instrument_id: int
    type: TransactionType
    quantity: float
    price: float
    fees: float = 0.0
    id: int = 0

    @property
    def amount(self) -> float:
        return self.quantity * self.price

    @property
    def cash_flow(self) -> float:
        """Dinero que entra (+) o sale (-) del bolsillo del inversor."""
        if self.type in ADDS:
            return -(self.amount + self.fees)
        return self.amount - self.fees


class OversellError(ValueError):
    pass


@dataclass
class Position:
    instrument_id: int
    quantity: float = 0.0
    cost_basis: float = 0.0  # coste de las participaciones que quedan (comisiones incluidas)
    realized_pnl: float = 0.0  # ganancia de lo ya vendido
    dividends: float = 0.0
    fees: float = 0.0

    @property
    def avg_price(self) -> float | None:
        return self.cost_basis / self.quantity if self.quantity > EPS else None

    @property
    def is_open(self) -> bool:
        return self.quantity > EPS


def sort_txs(txs: list[Tx]) -> list[Tx]:
    # El mismo día, primero las compras: así se puede comprar y vender en una misma fecha.
    # En un traspaso, primero sale el dinero del fondo de origen y luego entra en el de destino.
    order = {
        TransactionType.BUY: 0,
        TransactionType.DIVIDEND: 1,
        TransactionType.TRANSFER_OUT: 2,
        TransactionType.TRANSFER_IN: 3,
        TransactionType.SELL: 4,
    }
    return sorted(txs, key=lambda t: (t.date, order[t.type], t.id))


def build_positions(txs: list[Tx]) -> dict[int, Position]:
    positions: dict[int, Position] = {}
    for t in sort_txs(txs):
        p = positions.setdefault(t.instrument_id, Position(t.instrument_id))
        p.fees += t.fees
        if t.type in ADDS:
            p.quantity += t.quantity
            p.cost_basis += t.amount + t.fees
        elif t.type in REMOVES:
            if t.quantity > p.quantity + EPS:
                raise OversellError(
                    f"El {t.date} se venden {t.quantity:g} participaciones, "
                    f"pero solo hay {p.quantity:g}"
                )
            cost_sold = p.cost_basis * (t.quantity / p.quantity)
            p.realized_pnl += t.amount - t.fees - cost_sold
            p.cost_basis -= cost_sold
            p.quantity -= t.quantity
            if p.quantity <= EPS:
                p.quantity, p.cost_basis = 0.0, 0.0
        else:
            p.dividends += t.amount - t.fees
    return positions


class PriceSeries:
    """Precios de un instrumento, con búsqueda del último precio conocido en una fecha."""

    def __init__(self, points: list[tuple[date, float]]):
        points = sorted(points)
        self.dates = [d for d, _ in points]
        self.closes = [c for _, c in points]

    def on(self, day: date) -> float | None:
        last = self.last_on(day)
        return last[1] if last else None

    def last_on(self, day: date) -> tuple[date, float] | None:
        """Último (fecha, precio) publicado en `day` o antes."""
        i = bisect_right(self.dates, day)
        return (self.dates[i - 1], self.closes[i - 1]) if i else None

    def __bool__(self) -> bool:
        return bool(self.dates)


@dataclass
class DayValue:
    date: date
    value: float  # valor de mercado al cierre
    invested: float  # aportaciones netas acumuladas
    flow: float  # aportación neta de ese día


def daily_history(txs: list[Tx], prices: dict[int, PriceSeries], end: date) -> list[DayValue]:
    """Valor de la cartera cada día con precio, desde la primera operación hasta `end`."""
    txs = sort_txs(txs)
    if not txs:
        return []
    start = txs[0].date
    days = {t.date for t in txs}
    for series in prices.values():
        days.update(d for d in series.dates if start <= d <= end)
    days = sorted(d for d in days if d <= end)

    by_day: dict[date, list[Tx]] = defaultdict(list)
    for t in txs:
        by_day[t.date].append(t)

    holdings: dict[int, float] = defaultdict(float)
    # Precio de la última operación: se usa si es más reciente que el último precio publicado
    # (los fondos publican su valor con días de retraso).
    last_tx: dict[int, tuple[date, float]] = {}
    invested = 0.0
    history = []
    for day in days:
        flow = 0.0
        for t in by_day.get(day, []):
            if t.type in ADDS:
                holdings[t.instrument_id] += t.quantity
            elif t.type in REMOVES:
                holdings[t.instrument_id] -= t.quantity
            if t.type != TransactionType.DIVIDEND:
                last_tx[t.instrument_id] = (t.date, t.price)
            flow -= t.cash_flow
        invested += flow
        value = 0.0
        for inst, qty in holdings.items():
            if qty > EPS:
                value += qty * _price(prices.get(inst), last_tx.get(inst), day)
        history.append(DayValue(day, value, invested, flow))
    return history


def _price(series: PriceSeries | None, last_tx: tuple[date, float] | None, day: date) -> float:
    published = series.last_on(day) if series else None
    if published is None or (last_tx is not None and last_tx[0] > published[0]):
        return last_tx[1] if last_tx else 0.0
    return published[1]


def time_weighted_returns(history: list[DayValue]) -> list[float]:
    """Rentabilidad acumulada ponderada por tiempo (TWR) en cada día.

    Mide cómo lo han hecho las inversiones sin que influya cuándo ni cuánto dinero se metió:
    se encadenan las rentabilidades diarias quitando el efecto de las aportaciones.
    """
    cumulative = []
    growth = 1.0
    prev_value = 0.0
    for d in history:
        # Las aportaciones cuentan desde el inicio del día; las retiradas, al final.
        base = prev_value + max(d.flow, 0.0)
        if base > EPS:
            growth *= 1 + (d.value - prev_value - d.flow) / base
        cumulative.append(growth - 1)
        prev_value = d.value
    return cumulative


def xirr(flows: list[tuple[date, float]]) -> float | None:
    """Rentabilidad anual ponderada por dinero (TIR / XIRR).

    Es el interés anual que, aplicado a cada flujo según su fecha, deja el total en cero.
    Responde a "¿qué interés anual me ha dado MI dinero, teniendo en cuenta cuándo lo metí?".
    """
    flows = [(d, a) for d, a in flows if abs(a) > EPS]
    if len(flows) < 2 or all(a >= 0 for _, a in flows) or all(a <= 0 for _, a in flows):
        return None
    t0 = min(d for d, _ in flows)
    years = [((d - t0).days / 365.0, a) for d, a in flows]
    if max(y for y, _ in years) < EPS:
        return None

    def npv(rate: float) -> float:
        return sum(a / (1 + rate) ** y for y, a in years)

    def d_npv(rate: float) -> float:
        return sum(-y * a / (1 + rate) ** (y + 1) for y, a in years)

    rate = 0.1
    for _ in range(100):  # método de Newton
        f, df = npv(rate), d_npv(rate)
        if abs(df) < EPS:
            break
        new = rate - f / df
        if new <= -0.9999 or new != new:  # se sale del rango válido: probar bisección
            break
        if abs(new - rate) < 1e-10:
            return new
        rate = new

    lo, hi = -0.9999, 10.0  # bisección: más lenta pero siempre converge si hay solución
    if npv(lo) * npv(hi) > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        if npv(lo) * npv(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def annualize(total_return: float, start: date, end: date) -> float | None:
    """Pasa una rentabilidad total a anual. Solo tiene sentido con más de un año de datos."""
    years = (end - start).days / 365.0
    if years < 1 or total_return <= -1:
        return None
    return (1 + total_return) ** (1 / years) - 1


def benchmark_history(history: list[DayValue], benchmark: PriceSeries) -> list[float | None]:
    """Valor que tendría la cartera si cada aportación se hubiera invertido en el índice.

    Es la comparación más justa: mismo dinero, mismas fechas, distinta inversión.
    """
    units = 0.0
    values: list[float | None] = []
    for d in history:
        price = benchmark.on(d.date) or (benchmark.closes[0] if benchmark else None)
        if price is None:
            values.append(None)
            continue
        units += d.flow / price
        values.append(max(units, 0.0) * price)
    return values
