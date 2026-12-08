"""Valoración frente a la propia historia: ¿está la empresa cara o barata respecto a sí misma?

Para cada cierre de ejercicio se calcula la valoración que tenía con el precio de ese día.
Con solo 4-5 años de historia es una pista, no una conclusión: un PER "bajo frente a su
historia" puede estar justificado si el negocio ha empeorado.
"""

import statistics
from bisect import bisect_right
from datetime import date

from app.analysis.financials import Financials
from app.analysis.metrics import _div

# métrica -> True si "más alto = más caro"
VALUATION_METRICS = {
    "pe": True,
    "ev_to_ebitda": True,
    "price_to_book": True,
    "fcf_yield": False,
    "dividend_yield": False,
}


def _price_on(prices: list[tuple[date, float]], day: date) -> float | None:
    i = bisect_right([d for d, _ in prices], day)
    if not i:
        return None
    d, p = prices[i - 1]
    return p if (day - d).days <= 10 else None  # precio de hace más de 10 días: no vale


def valuation_by_year(f: Financials, prices: list[tuple[date, float]]) -> list[dict]:
    """Valoración en cada cierre de ejercicio (del más antiguo al más reciente)."""
    prices = sorted(prices)
    latest_shares = next((f.get("shares", y) for y in f.years if f.get("shares", y)), None)
    rows = []
    for y in sorted(f.years):
        price = _price_on(prices, y)
        shares = f.get("shares", y) or latest_shares
        if price is None or not shares:
            continue
        mcap = price * shares
        ni, equity, ebitda = f.get("net_income", y), f.get("equity", y), f.get("ebitda", y)
        debt, cash = f.get("total_debt", y), f.get("cash", y)
        net_debt = debt - cash if debt is not None and cash is not None else None
        fcf, paid = f.get("free_cash_flow", y), f.get("dividends_paid", y)
        rows.append(
            {
                "year": y,
                "price": price,
                "market_cap": mcap,
                "pe": _div(mcap, ni) if (ni or 0) > 0 else None,
                "ev_to_ebitda": (
                    _div(mcap + net_debt, ebitda)
                    if net_debt is not None and (ebitda or 0) > 0
                    else None
                ),
                "price_to_book": _div(mcap, equity) if (equity or 0) > 0 else None,
                "fcf_yield": _div(fcf, mcap),
                "dividend_yield": abs(paid) / mcap if paid is not None else None,
            }
        )
    return rows


def compare_with_history(current: dict[str, float | None], rows: list[dict]) -> dict[str, dict]:
    """Para cada métrica: valor actual, mediana histórica y si hoy está más cara o más barata."""
    result = {}
    for metric, higher_is_expensive in VALUATION_METRICS.items():
        past = [r[metric] for r in rows if r.get(metric) is not None]
        now = current.get(metric)
        if now is None or len(past) < 3:
            result[metric] = {
                "current": now,
                "median": None,
                "min": None,
                "max": None,
                "verdict": None,
                "years": len(past),
            }
            continue
        median = statistics.median(past)
        diff = _div(now - median, abs(median))
        verdict = None
        if diff is not None:
            cheaper = diff < 0 if higher_is_expensive else diff > 0
            if abs(diff) < 0.15:
                verdict = "en su media"
            else:
                verdict = "más barata que su media" if cheaper else "más cara que su media"
        result[metric] = {
            "current": now,
            "median": median,
            "min": min(past),
            "max": max(past),
            "verdict": verdict,
            "diff": diff,
            "years": len(past),
        }
    return result
