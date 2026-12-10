"""Métricas de una empresa calculadas por nosotros a partir de sus cuentas y su precio.

Todo son funciones puras: reciben datos y devuelven números, sin base de datos.
Si falta algún dato, la métrica vale None (nunca se inventa un valor).
"""

import math
from dataclasses import dataclass, field
from datetime import date

from app.analysis.financials import Financials


def _div(a: float | None, b: float | None) -> float | None:
    if a is None or b is None or b == 0:
        return None
    return a / b


def _avg(a: float | None, b: float | None) -> float | None:
    if a is None:
        return b
    if b is None:
        return a
    return (a + b) / 2


def cagr(first: float | None, last: float | None, years: float) -> float | None:
    """Crecimiento anual compuesto. Solo con valores positivos (si no, no tiene sentido)."""
    if first is None or last is None or first <= 0 or last <= 0 or years <= 0:
        return None
    return (last / first) ** (1 / years) - 1


@dataclass
class MarketData:
    price: float | None = None
    market_cap: float | None = None
    dividend_rate: float | None = None
    trailing_dividend_rate: float | None = None
    analyst_count: int | None = None
    target_mean: float | None = None
    target_high: float | None = None
    target_low: float | None = None
    recommendation_mean: float | None = None
    strong_buy: int | None = None
    buy: int | None = None
    hold: int | None = None
    sell: int | None = None
    strong_sell: int | None = None


def fundamental_metrics(f: Financials, m: MarketData) -> dict[str, float | None]:
    """Ratios del último año disponible."""
    rev, rev_prev = f.latest("revenue"), f.latest("revenue", 1)
    ni, ni_prev = f.latest("net_income"), f.latest("net_income", 1)
    equity, equity_prev = f.latest("equity"), f.latest("equity", 1)
    assets, assets_prev = f.latest("total_assets"), f.latest("total_assets", 1)
    ebit, ebitda = f.latest("ebit"), f.latest("ebitda")
    debt, cash = f.latest("total_debt"), f.latest("cash")
    fcf = f.latest("free_cash_flow")
    if (
        fcf is None
        and f.latest("operating_cash_flow") is not None
        and f.latest("capex") is not None
    ):
        fcf = f.latest("operating_cash_flow") + f.latest("capex")  # capex viene en negativo
    tax = f.latest("tax_rate")
    nopat = ebit * (1 - min(max(tax, 0), 0.5)) if ebit is not None and tax is not None else None
    net_debt = debt - cash if debt is not None and cash is not None else None
    interest = f.latest("interest_expense")

    revenues = f.series("revenue")
    revenue_cagr = (
        cagr(revenues[0][1], revenues[-1][1], (revenues[-1][0] - revenues[0][0]).days / 365.25)
        if len(revenues) >= 3
        else None
    )
    shares, shares_prev = f.latest("shares"), f.latest("shares", 1)

    mcap = m.market_cap
    ev = mcap + net_debt if mcap is not None and net_debt is not None else None

    # Rentabilidad por dividendo: hay dos estimaciones y cada una falla en un caso distinto:
    # - lo pagado en efectivo según las cuentas: no ve los dividendos en acciones (p. ej. el
    #   "dividendo flexible" de Iberdrola);
    # - el dividendo de la fuente: a veces es solo el último pago semestral (p. ej. Inditex).
    # Se toma la mayor de las dos... salvo que la fuente confirme su dividendo con lo pagado en
    # los últimos 12 meses: entonces es el bueno. Pasa cuando la empresa lo recorta (Telefónica:
    # las cuentas aún reflejan el dividendo viejo y además incluyen lo pagado a minoritarios).
    paid = f.latest("dividends_paid")
    rate, trailing = m.dividend_rate, m.trailing_dividend_rate
    confirmed = bool(rate and trailing and abs(rate - trailing) <= 0.15 * rate)
    estimates = [
        abs(paid) / mcap if paid is not None and mcap and not confirmed else None,
        rate / m.price if rate and m.price else None,
    ]
    estimates = [e for e in estimates if e is not None]
    dividend_yield = max(estimates) if estimates else (0.0 if m.price else None)

    return {
        # Crecimiento
        "revenue_growth": _div(rev - rev_prev, abs(rev_prev)) if rev and rev_prev else None,
        "revenue_cagr": revenue_cagr,
        # Si el beneficio anterior era casi cero, el % no significa nada (de 0,1 a 1,4 M = +900 %).
        "net_income_growth": (
            _div(ni - ni_prev, abs(ni_prev))
            if ni is not None and ni_prev and rev_prev and abs(ni_prev) >= 0.01 * abs(rev_prev)
            else None
        ),
        # Márgenes
        "gross_margin": _div(f.latest("gross_profit"), rev),
        "operating_margin": _div(f.latest("operating_income"), rev),
        "net_margin": _div(ni, rev),
        "fcf_margin": _div(fcf, rev),
        # Rentabilidad sobre el capital
        "roe": _div(ni, _avg(equity, equity_prev)) if (equity or 0) > 0 else None,
        "roa": _div(ni, _avg(assets, assets_prev)),
        "roic": _div(nopat, f.latest("invested_capital")),
        # Solvencia
        "debt_to_equity": _div(debt, equity) if (equity or 0) > 0 else None,
        "net_debt_to_ebitda": _div(net_debt, ebitda) if (ebitda or 0) > 0 else None,
        "interest_coverage": _div(ebit, abs(interest)) if interest else None,
        "current_ratio": _div(f.latest("current_assets"), f.latest("current_liabilities")),
        # Caja y accionistas
        "fcf_to_net_income": _div(fcf, ni) if (ni or 0) > 0 else None,
        "share_dilution": _div(shares - shares_prev, shares_prev)
        if shares and shares_prev
        else None,
        # Valoración (con el precio de hoy y las últimas cuentas)
        "pe": _div(mcap, ni) if (ni or 0) > 0 else None,
        "earnings_yield": _div(ni, mcap),
        "price_to_book": _div(mcap, equity) if (equity or 0) > 0 else None,
        "price_to_sales": _div(mcap, rev),
        "ev_to_ebitda": _div(ev, ebitda) if (ebitda or 0) > 0 else None,
        "fcf_yield": _div(fcf, mcap),
        "dividend_yield": dividend_yield,
        # Datos de apoyo
        "market_cap": mcap,
        "net_debt": net_debt,
        "free_cash_flow": fcf,
        "years_of_data": float(len(f.years)),
    }


@dataclass
class Criterion:
    name: str
    passed: bool | None  # None = no se puede evaluar por falta de datos
    detail: str


@dataclass
class ScoreResult:
    score: float | None
    max_score: float
    evaluated: int  # cuántos criterios se han podido evaluar
    criteria: list[Criterion] = field(default_factory=list)
    zone: str | None = None
    note: str | None = None


def piotroski(f: Financials) -> ScoreResult:
    """Piotroski F-score (0-9): ¿está mejorando la salud de la empresa respecto al año anterior?

    Un punto por cada criterio que se cumple. 8-9 = fuerte, 0-2 = débil.
    """
    g = f.latest
    roa, roa_prev = (
        _div(g("net_income"), g("total_assets")),
        _div(g("net_income", 1), g("total_assets", 1)),
    )
    cfo, ni = g("operating_cash_flow"), g("net_income")
    lev = _div(g("long_term_debt") or 0.0, g("total_assets"))
    lev_prev = _div(g("long_term_debt", 1) or 0.0, g("total_assets", 1))
    cr = _div(g("current_assets"), g("current_liabilities"))
    cr_prev = _div(g("current_assets", 1), g("current_liabilities", 1))
    gm, gm_prev = _div(g("gross_profit"), g("revenue")), _div(g("gross_profit", 1), g("revenue", 1))
    at, at_prev = _div(g("revenue"), g("total_assets")), _div(g("revenue", 1), g("total_assets", 1))
    shares, shares_prev = g("shares"), g("shares", 1)

    def cmp(a, b, better):
        if a is None or b is None:
            return None
        return a > b if better == "more" else a < b

    criteria = [
        Criterion("Beneficio positivo", None if roa is None else roa > 0, "ROA > 0"),
        Criterion("Genera caja", None if cfo is None else cfo > 0, "Flujo de caja operativo > 0"),
        Criterion(
            "Rentabilidad al alza", cmp(roa, roa_prev, "more"), "ROA mayor que el año anterior"
        ),
        Criterion(
            "Beneficio respaldado por caja",
            None if cfo is None or ni is None else cfo > ni,
            "Flujo de caja operativo > beneficio neto (calidad del beneficio)",
        ),
        Criterion(
            "Menos endeudamiento", cmp(lev, lev_prev, "less"), "Deuda a largo / activos baja"
        ),
        Criterion("Más liquidez", cmp(cr, cr_prev, "more"), "Ratio de liquidez corriente sube"),
        Criterion(
            "Sin ampliar capital",
            None if shares is None or shares_prev is None else shares <= shares_prev * 1.005,
            "No ha emitido acciones nuevas (no diluye al accionista)",
        ),
        Criterion("Margen bruto al alza", cmp(gm, gm_prev, "more"), "Margen bruto mayor"),
        Criterion("Usa mejor sus activos", cmp(at, at_prev, "more"), "Ventas / activos mayor"),
    ]
    evaluated = [c for c in criteria if c.passed is not None]
    score = float(sum(c.passed for c in evaluated)) if len(evaluated) >= 6 else None
    zone = None
    if score is not None:
        zone = "fuerte" if score >= 7 else "débil" if score <= 3 else "media"
    return ScoreResult(score, 9, len(evaluated), criteria, zone)


FINANCIAL_SECTORS = {"Financial Services", "Real Estate"}


# El Z original (1968) se diseñó con empresas industriales. Para el resto se usa el Z''
# (Altman, 1995), que quita "ventas / activos": esa variable castiga a negocios con muchos
# activos y pocas ventas (eléctricas, telecos, autopistas) aunque estén sanos.
MANUFACTURING_SECTORS = {"Industrials", "Basic Materials"}


def altman_z(f: Financials, market_cap: float | None, sector: str | None) -> ScoreResult:
    """Altman Z-score: riesgo de quiebra en los próximos ~2 años.

    Z (industria):  > 2,99 segura · 1,81-2,99 gris · < 1,81 riesgo.
    Z'' (resto):    > 2,60 segura · 1,10-2,60 gris · < 1,10 riesgo.
    No sirve para bancos, aseguradoras ni inmobiliarias (sus balances son distintos).
    """
    if sector in FINANCIAL_SECTORS:
        return ScoreResult(None, 0, 0, note="No aplicable a bancos, seguros e inmobiliarias")
    g = f.latest
    ta = g("total_assets")
    working_capital = _div(_sub(g("current_assets"), g("current_liabilities")), ta)
    manufacturing = sector in MANUFACTURING_SECTORS
    if manufacturing:
        parts = {
            "Capital circulante / activos": (1.2, working_capital),
            "Beneficios retenidos / activos": (1.4, _div(g("retained_earnings"), ta)),
            "EBIT / activos": (3.3, _div(g("ebit"), ta)),
            "Capitalización / pasivos": (0.6, _div(market_cap, g("total_liabilities"))),
            "Ventas / activos": (1.0, _div(g("revenue"), ta)),
        }
        safe, distress, model = 2.99, 1.81, "Z original (empresas industriales)"
    else:
        parts = {
            "Capital circulante / activos": (6.56, working_capital),
            "Beneficios retenidos / activos": (3.26, _div(g("retained_earnings"), ta)),
            "EBIT / activos": (6.72, _div(g("ebit"), ta)),
            "Patrimonio contable / pasivos": (1.05, _div(g("equity"), g("total_liabilities"))),
        }
        safe, distress, model = 2.6, 1.1, "Z'' (empresas no industriales)"
    criteria = [
        Criterion(k, None if v is None else True, "sin dato" if v is None else f"{w} × {v:.3f}")
        for k, (w, v) in parts.items()
    ]
    if any(v is None for _, v in parts.values()):
        return ScoreResult(
            None,
            0,
            sum(v is not None for _, v in parts.values()),
            criteria,
            note=f"{model}: faltan datos para calcularlo",
        )
    z = sum(w * v for w, v in parts.values())
    zone = "segura" if z > safe else "gris" if z >= distress else "riesgo"
    note = f"{model}: > {safe:g} segura · {distress:g}-{safe:g} gris · < {distress:g} riesgo"
    note = note.replace(".", ",")

    # En cuentas españolas, los beneficios acumulados suelen ir a "reservas" y la fuente solo
    # clasifica como "beneficios retenidos" una parte pequeña: el Z sale más bajo de lo real.
    retained, equity = g("retained_earnings"), g("equity")
    if retained is not None and equity and equity > 0 and retained < 0.2 * equity:
        if zone != "segura":
            zone = f"{zone} (no concluyente)"
        note += (
            ". Ojo: los «beneficios retenidos» de la fuente parecen no incluir las reservas "
            "(habitual en cuentas españolas), así que el resultado puede salir más bajo de lo real"
        )
    return ScoreResult(z, 0, len(parts), criteria, zone, note)


def _sub(a: float | None, b: float | None) -> float | None:
    return None if a is None or b is None else a - b


def analyst_view(m: MarketData) -> dict[str, float | None | str]:
    """Resumen de los analistas, con lo importante: cuántos son y cuánto discrepan."""
    counts = [m.strong_buy, m.buy, m.hold, m.sell, m.strong_sell]
    total = sum(c or 0 for c in counts) or m.analyst_count
    upside = _div(m.target_mean, m.price)
    dispersion = (
        _div(m.target_high - m.target_low, m.target_mean)
        if m.target_high is not None and m.target_low is not None
        else None
    )
    rec = m.recommendation_mean
    consensus = None
    if rec is not None:
        consensus = (
            "compra fuerte"
            if rec < 1.5
            else "compra"
            if rec < 2.5
            else "mantener"
            if rec < 3.5
            else "venta"
            if rec < 4.5
            else "venta fuerte"
        )
    if not total:
        reliability = "sin cobertura"
    elif total < 3:
        reliability = "muy baja (menos de 3 analistas)"
    elif total < 8:
        reliability = "baja"
    elif total < 15:
        reliability = "media"
    else:
        reliability = "alta"
    return {
        "analyst_count": float(total) if total else None,
        "upside": upside - 1 if upside is not None else None,
        "target_dispersion": dispersion,
        "recommendation_mean": rec,
        "consensus": consensus,
        "coverage_reliability": reliability,
    }


def price_metrics(prices: list[tuple[date, float]], today: date) -> dict[str, float | None]:
    """Métricas de comportamiento del precio: rentabilidad reciente, volatilidad, caídas."""
    if len(prices) < 30:
        return {
            "return_6m": None,
            "return_12m": None,
            "volatility_1y": None,
            "max_drawdown_5y": None,
        }
    prices = sorted(prices)

    def price_ago(days: int) -> float | None:
        """Último precio de hace `days` días (None si el histórico no llega tan atrás)."""
        older = [p for d, p in prices if (today - d).days >= days]
        return older[-1] if older else None

    last = prices[-1][1]
    year = [p for d, p in prices if (today - d).days <= 365]
    rets = [math.log(b / a) for a, b in zip(year, year[1:], strict=False) if a > 0 and b > 0]
    vol = None
    if len(rets) > 20:
        mean = sum(rets) / len(rets)
        vol = math.sqrt(sum((r - mean) ** 2 for r in rets) / (len(rets) - 1)) * math.sqrt(252)

    peak, mdd = 0.0, 0.0
    for d, p in prices:
        if (today - d).days > 5 * 365:
            continue
        peak = max(peak, p)
        mdd = min(mdd, p / peak - 1)

    p6, p12 = price_ago(182), price_ago(365)
    return {
        "return_6m": last / p6 - 1 if p6 else None,
        "return_12m": last / p12 - 1 if p12 else None,
        "volatility_1y": vol,
        "max_drawdown_5y": mdd if peak else None,
    }
