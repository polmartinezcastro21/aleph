"""Cifras de los últimos 12 meses (suma de los cuatro últimos trimestres).

Las cuentas anuales pueden tener casi un año de retraso; los trimestres dicen cómo va la
empresa ahora. Solo se calculan si hay cuatro trimestres seguidos (muchas empresas europeas
publican cada seis meses: para ellas no hay dato y se sigue usando el anual).
"""

from datetime import date

from app.analysis.financials import Financials

TTM_CONCEPTS = ("revenue", "net_income", "free_cash_flow")


def _consecutive(dates: list[date]) -> bool:
    return all(70 <= (dates[k] - dates[k + 1]).days <= 110 for k in range(len(dates) - 1))


def ttm(q: Financials, concept: str, offset: int = 0) -> tuple[float | None, date | None]:
    """Suma de 4 trimestres seguidos (offset=4: los cuatro anteriores, para comparar)."""
    points = sorted(((d, v) for d, v in q.series(concept)), reverse=True)
    window = points[offset : offset + 4]
    if len(window) < 4 or not _consecutive([d for d, _ in window]):
        return None, None
    return sum(v for _, v in window), window[0][0]


def year_over_year(q: Financials, concept: str) -> float | None:
    """Último trimestre frente al mismo trimestre del año anterior (la fuente solo da ~5)."""
    points = sorted(((d, v) for d, v in q.series(concept)), reverse=True)
    if not points:
        return None
    last_day, last = points[0]
    before = next((v for d, v in points[1:] if 350 <= (last_day - d).days <= 380), None)
    return (last - before) / abs(before) if before else None


def ttm_metrics(q: Financials, market_cap: float | None, today: date) -> dict[str, float | None]:
    ni, last = ttm(q, "net_income")
    fcf, _ = ttm(q, "free_cash_flow")
    days = [d for d, _ in q.series("net_income")] or [d for d, _ in q.series("revenue")]
    newest = max(days) if days else last
    return {
        "pe_ttm": market_cap / ni if market_cap and ni and ni > 0 else None,
        "net_income_q_yoy": year_over_year(q, "net_income"),
        "revenue_q_yoy": year_over_year(q, "revenue"),
        "fcf_yield_ttm": fcf / market_cap if fcf is not None and market_cap else None,
        "last_quarter_age": float((today - newest).days) if newest else None,
    }
