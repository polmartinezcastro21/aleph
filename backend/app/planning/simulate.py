"""Simulador de Montecarlo: miles de futuros posibles a partir del pasado real.

Cada futuro se construye encadenando BLOQUES de 12 meses seguidos tomados al azar de la historia
de un índice (si se cogieran meses sueltos, las crisis se "diluirían" y el resultado parecería
más tranquilo de lo que es). La parte de bonos se simula con una rentabilidad y un riesgo dados.

No es una predicción: es el abanico de lo que podría pasar si el futuro se pareciera al pasado.
"""

import random
from dataclasses import dataclass, field


@dataclass
class Plan:
    initial: float = 0.0
    monthly: float = 300.0
    years: int = 20
    annual_increase: float = 0.0  # cuánto sube la aportación cada año (0,02 = 2 %)
    equity_share: float = 1.0  # parte en bolsa (el resto, en bonos)
    bond_return: float = 0.025  # rentabilidad anual esperada de los bonos
    bond_volatility: float = 0.05
    costs: float = 0.002  # comisiones anuales (TER), 0,2 %
    inflation: float = 0.02
    goal: float | None = None  # objetivo de dinero (en euros de hoy)
    paths: int = 5000
    block_months: int = 12
    seed: int = 42


@dataclass
class Result:
    years: list[int]
    contributed: list[float]
    percentiles: dict[int, list[float]]  # percentil -> valor al final de cada año
    percentiles_real: dict[int, list[float]]  # lo mismo, en euros de hoy
    prob_goal: float | None
    prob_loss: float  # probabilidad de acabar con menos de lo aportado
    median_worst_drawdown: float
    final_sample: list[float] = field(default_factory=list)  # para dibujar la distribución


PCTS = (10, 25, 50, 75, 90)


def _percentile(sorted_values: list[float], p: float) -> float:
    k = (len(sorted_values) - 1) * p / 100
    lo = int(k)
    hi = min(lo + 1, len(sorted_values) - 1)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (k - lo)


def simulate(equity_monthly_returns: list[float], plan: Plan) -> Result:
    if len(equity_monthly_returns) < plan.block_months * 2:
        raise ValueError("Hace falta más historia para simular")
    rng = random.Random(plan.seed)
    months = plan.years * 12
    n_hist = len(equity_monthly_returns)
    bond_mu = (1 + plan.bond_return) ** (1 / 12) - 1
    bond_sigma = plan.bond_volatility / 12**0.5
    cost_m = (1 + plan.costs) ** (1 / 12) - 1
    infl_m = (1 + plan.inflation) ** (1 / 12) - 1

    by_year: list[list[float]] = [[] for _ in range(plan.years)]
    finals, drawdowns = [], []
    contributed_by_year = []
    for path in range(plan.paths):
        value = plan.initial
        peak, worst = value, 0.0
        contribution = plan.monthly
        contributed = plan.initial
        m = 0
        while m < months:
            start = rng.randrange(0, n_hist - plan.block_months + 1)
            for r_eq in equity_monthly_returns[start : start + plan.block_months]:
                if m >= months:
                    break
                if m and m % 12 == 0:
                    contribution *= 1 + plan.annual_increase
                value += contribution  # se aporta al principio de cada mes
                contributed += contribution
                r_bond = rng.gauss(bond_mu, bond_sigma)
                r = plan.equity_share * r_eq + (1 - plan.equity_share) * r_bond
                value *= (1 + r) * (1 - cost_m)
                peak = max(peak, value)
                if peak > 0:
                    worst = min(worst, value / peak - 1)
                m += 1
                if m % 12 == 0:
                    by_year[m // 12 - 1].append(value)
                    if path == 0:
                        contributed_by_year.append(contributed)
        finals.append(value)
        drawdowns.append(worst)

    percentiles, percentiles_real = {p: [] for p in PCTS}, {p: [] for p in PCTS}
    for y, values in enumerate(by_year, start=1):
        values.sort()
        deflator = (1 + infl_m) ** (12 * y)
        for p in PCTS:
            v = _percentile(values, p)
            percentiles[p].append(v)
            percentiles_real[p].append(v / deflator)

    deflator_end = (1 + infl_m) ** months
    total_contributed = contributed_by_year[-1] if contributed_by_year else plan.initial
    finals_sorted = sorted(finals)
    step = max(1, len(finals_sorted) // 400)
    return Result(
        years=list(range(1, plan.years + 1)),
        contributed=contributed_by_year,
        percentiles=percentiles,
        percentiles_real=percentiles_real,
        prob_goal=(
            sum(f / deflator_end >= plan.goal for f in finals) / len(finals) if plan.goal else None
        ),
        prob_loss=sum(f < total_contributed for f in finals) / len(finals),
        median_worst_drawdown=sorted(drawdowns)[len(drawdowns) // 2],
        final_sample=finals_sorted[::step],
    )


def monthly_returns(points: list[tuple]) -> list[float]:
    """Rentabilidades mensuales a partir de precios diarios (último precio de cada mes)."""
    last = {}
    for d, p in points:
        last[(d.year, d.month)] = p
    closes = [last[k] for k in sorted(last)]
    return [b / a - 1 for a, b in zip(closes, closes[1:], strict=False) if a > 0]
