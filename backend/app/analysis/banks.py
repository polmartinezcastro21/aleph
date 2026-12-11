"""Cifras para analizar bancos.

En un banco no sirven la caja libre, el EBITDA ni la deuda neta: su «materia prima» es el
dinero (depósitos y préstamos). Se mira en cambio lo rentable que es su patrimonio, lo que gana
prestando, lo eficiente que es y el colchón de capital que tiene.

La fuente gratuita no da el capital regulatorio (CET1) ni las provisiones por impagos: el
colchón se aproxima con el patrimonio tangible sobre los activos (como la «ratio de
apalancamiento» de los supervisores, que suele exigir al menos un 3 %).
"""

from app.analysis.financials import Financials


def is_bank(industry: str | None) -> bool:
    return bool(industry) and "bank" in industry.lower()


def _div(a: float | None, b: float | None) -> float | None:
    return a / b if a is not None and b not in (None, 0) else None


def _avg(f: Financials, concept: str) -> float | None:
    """Media del año actual y el anterior (para rentabilidades sobre saldos de balance)."""
    now, before = f.latest(concept), f.latest(concept, 1)
    if now is None:
        return None
    return (now + before) / 2 if before is not None else now


def bank_metrics(f: Financials, market_cap: float | None) -> dict[str, float | None]:
    ni = f.latest("net_income")
    nii, nii_prev = f.latest("net_interest_income"), f.latest("net_interest_income", 1)
    income = f.latest("revenue")
    # Gastos de funcionamiento: la partida completa si la hay; si no, gastos generales más
    # amortizaciones (cada banco lo publica a su manera en la fuente).
    costs = f.latest("operating_expense")
    if costs is None:
        sga, dep = f.latest("sga"), f.latest("depreciation")
        costs = sga + (dep or 0) if sga is not None else None
    tangible = f.latest("tangible_book")
    assets = f.latest("total_assets")
    loans = f.latest("net_loans")
    paid = f.latest("dividends_paid")
    buybacks = f.latest("buybacks")
    returned = abs(paid or 0) + abs(buybacks or 0)
    return {
        "rote": _div(ni, _avg(f, "tangible_book")),
        "bank_roa": _div(ni, _avg(f, "total_assets")),
        "net_interest_margin": _div(nii, _avg(f, "total_assets")),
        "cost_to_income": _div(costs, income),
        "tangible_equity_ratio": _div(tangible, assets),
        "loans_to_assets": _div(loans, assets),
        "price_to_tangible_book": _div(market_cap, tangible) if (tangible or 0) > 0 else None,
        "shareholder_yield": _div(returned, market_cap) if returned else None,
        "nii_growth": _div(nii - nii_prev, abs(nii_prev)) if nii is not None and nii_prev else None,
    }


BANK_METRICS = list(bank_metrics(Financials({}), None))
