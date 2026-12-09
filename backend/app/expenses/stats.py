"""Resúmenes de gastos e ingresos por mes y por categoría (funciones puras)."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from app.models import CategoryKind


@dataclass(frozen=True)
class Mov:
    date: date
    amount: float  # negativo = gasto
    category_id: int | None
    kind: CategoryKind | None  # tipo de su categoría (None si no tiene)
    merchant: str = ""


def month_key(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def previous_months(month: str, n: int) -> list[str]:
    """Los `n` meses anteriores a `month` (sin incluirlo), del más antiguo al más reciente."""
    y, m = (int(x) for x in month.split("-"))
    out = []
    for _ in range(n):
        m -= 1
        if m == 0:
            y, m = y - 1, 12
        out.append(f"{y:04d}-{m:02d}")
    return out[::-1]


def _is_transfer(m: Mov) -> bool:
    return m.kind == CategoryKind.TRANSFER


@dataclass
class MonthTotals:
    month: str
    income: float = 0.0
    expenses: float = 0.0  # positivo
    invested: float = 0.0  # dinero enviado a inversión o a otras cuentas propias (neto)

    @property
    def savings(self) -> float:
        return self.income - self.expenses

    @property
    def savings_rate(self) -> float | None:
        return self.savings / self.income if self.income > 0 else None


def monthly(movs: list[Mov]) -> dict[str, MonthTotals]:
    """Ingresos, gastos y lo invertido de cada mes.

    Sin categoría también cuenta (por el signo): así el total cuadra con el banco.
    """
    out: dict[str, MonthTotals] = {}
    for m in movs:
        t = out.setdefault(month_key(m.date), MonthTotals(month_key(m.date)))
        if _is_transfer(m):
            t.invested -= m.amount
        elif m.amount < 0:
            t.expenses -= m.amount
        else:
            t.income += m.amount
    return out


def by_category(movs: list[Mov], month: str) -> dict[int | None, float]:
    """Gasto (positivo) o ingreso de cada categoría en un mes."""
    totals: dict[int | None, float] = defaultdict(float)
    for m in movs:
        if month_key(m.date) == month:
            totals[m.category_id] += -m.amount if m.amount < 0 else m.amount
    return dict(totals)


def average_by_category(movs: list[Mov], months: list[str]) -> dict[int | None, float]:
    """Media mensual de cada categoría en esos meses (los meses sin gasto cuentan como 0)."""
    if not months:
        return {}
    wanted = set(months)
    totals: dict[int | None, float] = defaultdict(float)
    for m in movs:
        if month_key(m.date) in wanted:
            totals[m.category_id] += abs(m.amount)
    return {k: v / len(months) for k, v in totals.items()}


def savings_capacity(totals: dict[str, MonthTotals], months: list[str]) -> float | None:
    """Ahorro medio de los meses completos con datos (lo que se podría invertir cada mes)."""
    values = [totals[m].savings for m in months if m in totals]
    return sum(values) / len(values) if values else None


def top_merchants(movs: list[Mov], month: str, n: int = 8) -> list[tuple[str, float, int]]:
    """Dónde más se ha gastado: (comercio, total, número de pagos)."""
    totals: dict[str, list[float]] = defaultdict(list)
    for m in movs:
        if month_key(m.date) == month and m.amount < 0 and not _is_transfer(m) and m.merchant:
            totals[m.merchant].append(-m.amount)
    ranked = sorted(totals.items(), key=lambda kv: -sum(kv[1]))[:n]
    return [(name, sum(v), len(v)) for name, v in ranked]
