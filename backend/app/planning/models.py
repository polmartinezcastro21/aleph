"""Carteras modelo: ¿qué tendrías si cada aportación la hubieras repartido como ellas?

Comparación justa: el mismo dinero, en las mismas fechas, repartido según el modelo (sin
rebalancear). Se usan ETFs indexados en euros del catálogo como representantes de cada parte.
"""

from dataclasses import dataclass

from app.portfolio.calc import DayValue, PriceSeries, benchmark_history

WORLD = "IE00B4L5Y983"  # MSCI World
EMERGING = "IE00BKM4GZ66"  # MSCI EM IMI
BONDS = "IE00BDBRDM35"  # renta fija global cubierta a euros
SP500 = "IE00B5BMR087"


@dataclass(frozen=True)
class Model:
    key: str
    name: str
    description: str
    weights: dict[str, float]  # ISIN → peso


MODELS = [
    Model("world", "Todo a bolsa mundial", "100 % en un indexado MSCI World.", {WORLD: 1.0}),
    Model(
        "three_fund",
        "Tres fondos (estilo Boglehead)",
        "60 % bolsa mundial, 10 % emergentes y 30 % bonos: la cartera sencilla más popular.",
        {WORLD: 0.6, EMERGING: 0.1, BONDS: 0.3},
    ),
    Model(
        "80_20",
        "80/20",
        "80 % bolsa mundial y 20 % bonos: algo menos de altibajos.",
        {WORLD: 0.8, BONDS: 0.2},
    ),
    Model(
        "60_40",
        "Equilibrada 60/40",
        "60 % bolsa mundial y 40 % bonos: la clásica prudente.",
        {WORLD: 0.6, BONDS: 0.4},
    ),
    Model("sp500", "Solo S&P 500", "100 % en las 500 mayores empresas de EE. UU.", {SP500: 1.0}),
]


def model_history(
    history: list[DayValue], weights: dict[str, float], series: dict[str, PriceSeries]
) -> list[float | None] | None:
    """Valor día a día del modelo con las aportaciones de la cartera. None si falta un precio."""
    if any(not series.get(isin) for isin in weights):
        return None
    total: list[float | None] = [0.0] * len(history)
    for isin, w in weights.items():
        scaled = [DayValue(d.date, d.value * w, d.invested * w, d.flow * w) for d in history]
        part = benchmark_history(scaled, series[isin])
        total = [
            None if t is None or p is None else t + p for t, p in zip(total, part, strict=True)
        ]
    return total
