"""Puntuaciones por factores, transparentes: percentil de cada métrica dentro del universo.

Ejemplo: un percentil 80 en "ROE" significa que la empresa tiene mejor ROE que el 80 % de las
empresas comparadas. Cada factor es la media de los percentiles de sus métricas. No hay ninguna
"caja negra": cada número se puede rastrear hasta el dato de origen.
"""

from dataclasses import dataclass

# factor -> [(métrica, sentido)]: +1 = más es mejor, -1 = menos es mejor
FACTORS: dict[str, list[tuple[str, int]]] = {
    "value": [
        ("earnings_yield", 1),
        ("fcf_yield", 1),
        ("price_to_book", -1),
        ("ev_to_ebitda", -1),
        ("dividend_yield", 1),
    ],
    "quality": [
        ("roe", 1),
        ("roic", 1),
        ("operating_margin", 1),
        ("fcf_to_net_income", 1),
        ("piotroski", 1),
    ],
    "growth": [("revenue_cagr", 1), ("revenue_growth", 1), ("net_income_growth", 1)],
    "solvency": [
        ("net_debt_to_ebitda", -1),
        ("interest_coverage", 1),
        ("current_ratio", 1),
        ("altman_z", 1),
    ],
    "momentum": [("return_12m", 1), ("return_6m", 1)],
    # La caída máxima es negativa: más cerca de 0 es mejor, por eso sentido +1.
    "stability": [("volatility_1y", -1), ("max_drawdown_5y", 1)],
    # Si los analistas suben o bajan sus previsiones de beneficio.
    "revisions": [("eps_revision_30d", 1), ("eps_revision_90d", 1), ("revision_breadth", 1)],
}

FACTOR_LABELS = {
    "value": "Valor (barata respecto a lo que gana)",
    "quality": "Calidad (rentable y con beneficio de verdad)",
    "growth": "Crecimiento",
    "solvency": "Solvencia (deuda bajo control)",
    "momentum": "Momento (cómo ha ido el precio)",
    "stability": "Estabilidad (poca volatilidad y caídas)",
    "revisions": "Revisiones (los analistas suben sus previsiones)",
}

# Por debajo de este número de empresas con dato, un percentil no es fiable.
MIN_PEERS = 5


def percentiles(values: dict[int, float | None], direction: int) -> dict[int, float]:
    """Percentil (0-100) de cada valor. Los empates reciben el mismo percentil."""
    present = {k: v * direction for k, v in values.items() if v is not None}
    n = len(present)
    if n < MIN_PEERS:
        return {}
    ordered = sorted(present.values())
    result = {}
    for k, v in present.items():
        below = sum(1 for x in ordered if x < v)
        equal = sum(1 for x in ordered if x == v)
        result[k] = 100 * (below + 0.5 * (equal - 1)) / (n - 1)
    return result


@dataclass
class FactorScore:
    score: float | None
    metrics: dict[str, float | None]  # percentil de cada métrica (None = sin dato)


def factor_scores(rows: dict[int, dict[str, float | None]]) -> dict[int, dict[str, FactorScore]]:
    """Calcula los factores de todas las empresas a la vez (los percentiles son relativos)."""
    metric_pct: dict[str, dict[int, float]] = {}
    for metrics in FACTORS.values():
        for metric, direction in metrics:
            metric_pct[metric] = percentiles({k: r.get(metric) for k, r in rows.items()}, direction)

    result: dict[int, dict[str, FactorScore]] = {}
    for k in rows:
        result[k] = {}
        for factor, metrics in FACTORS.items():
            pcts = {m: metric_pct[m].get(k) for m, _ in metrics}
            available = [p for p in pcts.values() if p is not None]
            # Se exige al menos la mitad de las métricas para dar una puntuación.
            score = sum(available) / len(available) if len(available) * 2 >= len(metrics) else None
            result[k][factor] = FactorScore(score, pcts)
    return result
