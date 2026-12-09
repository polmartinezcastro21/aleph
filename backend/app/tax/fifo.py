"""Ganancias y pérdidas según las reglas fiscales españolas, como funciones puras.

Reglas que se aplican:
- FIFO: al vender, salen primero las participaciones más antiguas de ese valor, sumando todas
  las carteras reales del inversor (la regla es por persona, no por bróker).
- Todo en euros, con el tipo de cambio del día de cada operación.
- Las comisiones de compra suben el valor de adquisición; las de venta bajan el de transmisión.
- Traspaso entre fondos: no tributa. Las participaciones nuevas heredan la fecha y el coste de
  las que salen del fondo de origen (también por FIFO).
- Regla de los dos meses (antiaplicación): una pérdida no se puede declarar si se compran
  valores iguales en los dos meses anteriores o posteriores a la venta (un año en fondos no
  cotizados). Queda "aplazada" y se declara cuando se venden esos valores comprados.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from app.models import TransactionType
from app.portfolio.calc import EPS, OversellError, sort_txs

# Meses de la regla antiaplicación según el tipo de valor.
WINDOW_MONTHS = {"stock": 2, "etf": 2, "fund": 12}


@dataclass(frozen=True)
class TaxEvent:
    """Una operación ya pasada a euros."""

    id: int
    date: date
    instrument_id: int
    type: TransactionType
    quantity: float
    amount_eur: float  # participaciones × precio (en dividendos, el bruto)
    fees_eur: float = 0.0
    withholding_eur: float = 0.0
    transfer_group: int | None = None


@dataclass
class Lot:
    """Participaciones compradas juntas que aún no se han vendido."""

    instrument_id: int
    acquired: date
    quantity: float
    cost: float  # valor de adquisición en euros (comisiones incluidas) de lo que queda
    buy_id: int
    origin_instrument_id: int  # si vino de un traspaso, el fondo donde se compró
    deferred_loss: float = 0.0  # pérdida aplazada (≤ 0) que se declara al vender este lote
    blocking_used: float = 0.0  # participaciones ya usadas para aplazar alguna pérdida


@dataclass
class LotUsed:
    acquired: date
    quantity: float
    cost: float
    origin_instrument_id: int


@dataclass
class Disposal:
    """Una venta (transmisión) con lo que hay que declarar."""

    id: int
    date: date
    instrument_id: int
    quantity: float
    proceeds: float  # valor de transmisión (ya sin las comisiones de venta)
    cost: float  # valor de adquisición
    lots: list[LotUsed]
    blocked_loss: float = 0.0  # parte de la pérdida aplazada por la regla de los dos meses (≤ 0)
    released_loss: float = 0.0  # pérdidas aplazadas antes que se declaran ahora (≤ 0)

    @property
    def gain(self) -> float:
        return self.proceeds - self.cost

    @property
    def taxable(self) -> float:
        """Lo que cuenta este año: la ganancia, sin lo aplazado, más lo que se libera."""
        return self.gain - self.blocked_loss + self.released_loss


@dataclass
class Dividend:
    id: int
    date: date
    instrument_id: int
    gross: float
    fees: float
    withholding: float


@dataclass
class Transfer:
    date: date
    from_instrument_id: int
    to_instrument_id: int
    value: float  # valor de mercado traspasado
    cost: float  # coste fiscal que se hereda
    lots: list[LotUsed]


@dataclass
class TaxResult:
    disposals: list[Disposal] = field(default_factory=list)
    dividends: list[Dividend] = field(default_factory=list)
    transfers: list[Transfer] = field(default_factory=list)
    open_lots: list[Lot] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def add_months(d: date, months: int) -> date:
    y, m = divmod(d.month - 1 + months, 12)
    year, month = d.year + y, m + 1
    for day in (d.day, 30, 29, 28):  # 31 de marzo + 1 mes → 30 de abril
        try:
            return date(year, month, day)
        except ValueError:
            continue
    raise ValueError(d)


def _take_fifo(lots: list[Lot], quantity: float) -> list[tuple[Lot, float, float, float]]:
    """Saca `quantity` participaciones de los lotes más antiguos.

    Devuelve (lote, cantidad, coste, pérdida aplazada que se libera) por cada trozo.
    """
    taken = []
    remaining = quantity
    while remaining > EPS and lots:
        lot = lots[0]
        q = min(lot.quantity, remaining)
        share = q / lot.quantity
        cost, released = lot.cost * share, lot.deferred_loss * share
        lot.cost -= cost
        lot.deferred_loss -= released
        lot.blocking_used = max(lot.blocking_used - q, 0.0)
        lot.quantity -= q
        remaining -= q
        taken.append((lot, q, cost, released))
        if lot.quantity <= EPS:
            lots.pop(0)
    return taken


def compute(events: list[TaxEvent], kinds: dict[int, str]) -> TaxResult:
    """Recorre las operaciones en orden y calcula ventas, dividendos y traspasos.

    `kinds` dice el tipo de cada instrumento ("stock", "etf" o "fund").
    """
    result = TaxResult()
    lots: dict[int, list[Lot]] = defaultdict(list)
    # Pérdidas que esperan a ver si hay compras en los meses siguientes:
    # instrumento → [[venta, hasta qué fecha, participaciones que faltan, pérdida por unidad]]
    watching: dict[int, list[list]] = defaultdict(list)
    pending: dict[int, tuple[TaxEvent, list[tuple[Lot, float, float, float]]]] = {}

    for e in sort_txs(events):
        inst = e.instrument_id
        orphan_in = e.type == TransactionType.TRANSFER_IN and e.transfer_group not in pending
        if e.type == TransactionType.BUY or orphan_in:
            if orphan_in:
                result.warnings.append(
                    f"Traspaso de entrada del {e.date} sin su salida: se trata como una compra"
                )
            lot = Lot(inst, e.date, e.quantity, e.amount_eur + e.fees_eur, e.id, inst)
            lots[inst].append(lot)
            _block_with_new_buy(lot, watching[inst])
        elif e.type == TransactionType.TRANSFER_IN:
            out, taken = pending.pop(e.transfer_group)
            total_out = sum(q for _, q, _, _ in taken)
            used = []
            for old, q, cost, released in taken:
                lots[inst].append(
                    Lot(
                        inst,
                        old.acquired,
                        e.quantity * q / total_out,
                        cost,
                        old.buy_id,
                        old.origin_instrument_id,
                        deferred_loss=released,
                    )
                )
                used.append(LotUsed(old.acquired, q, cost, old.origin_instrument_id))
            lots[inst].sort(key=lambda lot: (lot.acquired, lot.buy_id))
            result.transfers.append(
                Transfer(
                    e.date, out.instrument_id, inst, out.amount_eur, sum(u.cost for u in used), used
                )
            )
        elif e.type in (TransactionType.SELL, TransactionType.TRANSFER_OUT):
            available = sum(lot.quantity for lot in lots[inst])
            if e.quantity > available + EPS:
                raise OversellError(
                    f"El {e.date} salen {e.quantity:g} participaciones, pero solo hay {available:g}"
                )
            taken = _take_fifo(lots[inst], e.quantity)
            if e.type == TransactionType.TRANSFER_OUT and e.transfer_group is not None:
                pending[e.transfer_group] = (e, taken)
                continue
            if e.type == TransactionType.TRANSFER_OUT:
                result.warnings.append(
                    f"Traspaso de salida del {e.date} sin su entrada: se trata como una venta"
                )
            d = Disposal(
                id=e.id,
                date=e.date,
                instrument_id=inst,
                quantity=e.quantity,
                proceeds=e.amount_eur - e.fees_eur,
                cost=sum(c for _, _, c, _ in taken),
                lots=[
                    LotUsed(lot.acquired, q, c, lot.origin_instrument_id) for lot, q, c, _ in taken
                ],
                released_loss=sum(r for _, _, _, r in taken),
            )
            result.disposals.append(d)
            if d.gain < -EPS:
                months = WINDOW_MONTHS.get(kinds.get(inst, "stock"), 2)
                _block_loss(
                    d,
                    lots[inst],
                    watching[inst],
                    add_months(e.date, -months),
                    add_months(e.date, months),
                )
        else:  # dividendo
            result.dividends.append(
                Dividend(e.id, e.date, inst, e.amount_eur, e.fees_eur, e.withholding_eur)
            )

    for e, _ in pending.values():
        result.warnings.append(f"Traspaso del {e.date} sin fondo de destino")
    result.open_lots = [lot for group in lots.values() for lot in group]
    return result


def _block_loss(
    d: Disposal, lots: list[Lot], watching: list[list], since: date, until: date
) -> None:
    """Aplaza la pérdida de `d` si quedan (o se compran) valores iguales cerca de la venta."""
    per_unit = d.gain / d.quantity
    to_block = d.quantity
    # Compras de los meses anteriores que siguen en cartera después de la venta.
    for lot in lots:
        if to_block <= EPS:
            break
        free = lot.quantity - lot.blocking_used
        if lot.acquired >= since and free > EPS:
            q = min(free, to_block)
            lot.blocking_used += q
            lot.deferred_loss += per_unit * q
            d.blocked_loss += per_unit * q
            to_block -= q
    # Compras de los meses siguientes: se comprueban cuando lleguen.
    if to_block > EPS:
        watching.append([d, until, to_block, per_unit])


def _block_with_new_buy(lot: Lot, watching: list[list]) -> None:
    for w in watching:
        d, until, to_block, per_unit = w
        free = lot.quantity - lot.blocking_used
        if to_block <= EPS or free <= EPS or lot.acquired > until or lot.acquired <= d.date:
            continue
        q = min(free, to_block)
        lot.blocking_used += q
        lot.deferred_loss += per_unit * q
        d.blocked_loss += per_unit * q
        w[2] -= q
    watching[:] = [w for w in watching if w[2] > EPS and w[1] >= lot.acquired]
