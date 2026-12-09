"""Riesgo explicado: volatilidad, nivel de riesgo del 1 al 7 y qué significa en euros.

La volatilidad mide cuánto sube y baja una inversión: es la desviación típica de sus
rentabilidades, pasada a un año. Con una volatilidad del 15 %, unos 2 de cada 3 años acaban
a ±15 puntos de la rentabilidad media.
"""

import math
from dataclasses import dataclass
from datetime import date, timedelta

from app.funds.metrics import Series, weekly

# Escala oficial europea (PRIIPs) del folleto KID: clase de riesgo de mercado según la
# volatilidad. El indicador del folleto (SRI) mezcla además el riesgo de crédito, así que la
# nuestra es una aproximación que suele coincidir en fondos y ETFs.
SRI_LIMITS = [(0.005, 1), (0.05, 2), (0.12, 3), (0.20, 4), (0.30, 5), (0.80, 6)]

WORDS = [(0.05, "muy baja"), (0.10, "baja"), (0.18, "media"), (0.30, "alta")]


def risk_class(vol: float | None) -> int | None:
    """Nivel de riesgo del 1 (casi sin altibajos) al 7 (altibajos enormes)."""
    if vol is None:
        return None
    for limit, cls in SRI_LIMITS:
        if vol < limit:
            return cls
    return 7


def risk_word(vol: float | None) -> str | None:
    if vol is None:
        return None
    for limit, word in WORDS:
        if vol < limit:
            return word
    return "muy alta"


@dataclass
class RiskView:
    volatility: float
    risk_class: int
    word: str
    typical_low: float  # 2 de cada 3 años acaban entre estos dos valores
    typical_high: float
    bad_year: float  # un año malo de los que pasan 1 de cada 20

    @property
    def sentence(self) -> str:
        return (
            f"En un año normal puede moverse entre {self.typical_low * 100:+.0f} % y "
            f"{self.typical_high * 100:+.0f} %; en un año malo (1 de cada 20), caer en torno "
            f"a un {abs(self.bad_year) * 100:.0f} %."
        )


def explain(vol: float | None, expected_return: float = 0.06) -> RiskView | None:
    """Traduce la volatilidad a rangos (suponiendo una rentabilidad media razonable)."""
    if vol is None or vol <= 0:
        return None
    return RiskView(
        volatility=vol,
        risk_class=risk_class(vol) or 1,
        word=risk_word(vol) or "",
        typical_low=expected_return - vol,
        typical_high=expected_return + vol,
        bad_year=min(expected_return - 1.65 * vol, 0.0),
    )


def weekly_return_table(series: dict[int, Series], years: float, today: date) -> dict:
    """Rentabilidades semanales de cada instrumento en las semanas que tienen todos."""
    since = today - timedelta(days=round(years * 365.25))
    weekly_prices = {
        i: weekly([(d, p) for d, p in pts if d >= since]) for i, pts in series.items() if pts
    }
    if not weekly_prices:
        return {}
    common = sorted(set.intersection(*(set(w) for w in weekly_prices.values())))
    out: dict[int, list[float]] = {i: [] for i in weekly_prices}
    for prev, week in zip(common, common[1:], strict=False):
        if all(weekly_prices[i][prev] > 0 for i in weekly_prices):
            for i, w in weekly_prices.items():
                out[i].append(w[week] / w[prev] - 1)
    return out


@dataclass
class PortfolioRisk:
    volatility: float
    weeks: int
    contributions: dict[int, float]  # parte del riesgo total que aporta cada posición (suma 1)
    diversification: float  # cuánto baja el riesgo por combinar (1 − vol / media ponderada)


def portfolio_risk(
    weights: dict[int, float], series: dict[int, Series], today: date, years: float = 3
) -> PortfolioRisk | None:
    """Volatilidad de la cartera entera (no la media: al combinar, los altibajos se compensan)."""
    weights = {i: w for i, w in weights.items() if w > 0 and series.get(i)}
    total = sum(weights.values())
    if not total:
        return None
    weights = {i: w / total for i, w in weights.items()}
    table = weekly_return_table({i: series[i] for i in weights}, years, today)
    n = len(next(iter(table.values()), []))
    if n < 26:  # menos de medio año en común: no es fiable
        return None
    ids = list(weights)
    means = {i: sum(table[i]) / n for i in ids}

    def cov(a: int, b: int) -> float:
        return sum(
            (x - means[a]) * (y - means[b]) for x, y in zip(table[a], table[b], strict=True)
        ) / (n - 1)

    covs = {(a, b): cov(a, b) for a in ids for b in ids}
    var_p = sum(weights[a] * weights[b] * covs[(a, b)] for a in ids for b in ids)
    if var_p <= 0:
        return None
    contributions = {
        a: weights[a] * sum(weights[b] * covs[(a, b)] for b in ids) / var_p for a in ids
    }
    vol_p = math.sqrt(var_p * 52)
    weighted_avg = sum(weights[i] * math.sqrt(covs[(i, i)] * 52) for i in ids)
    return PortfolioRisk(
        volatility=vol_p,
        weeks=n,
        contributions=contributions,
        diversification=1 - vol_p / weighted_avg if weighted_avg > 0 else 0.0,
    )
