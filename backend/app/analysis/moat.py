# ruff: noqa: E501 - frases largas en español, más claras en una línea
"""Foso económico, incertidumbre y estrellas (a la manera de Morningstar, pero con números).

- **Foso**: una empresa con foso gana mucho más de lo que le cuesta su capital, y lo mantiene
  año tras año porque algo protege su negocio (marca, patentes, costes bajos, clientes atados…).
  Aquí se aproxima con lo que se puede medir: la rentabilidad sobre el capital (ROIC; en bancos
  e inmobiliarias, la del patrimonio, ROE) alta, estable y sin márgenes que se hundan.
- **Incertidumbre**: lo difícil que es estimar su valor. Sube si nuestros modelos de valor justo
  dan cifras muy distintas, si la cotización se mueve mucho, si tiene mucha deuda o si sus
  beneficios van y vienen.
- **Estrellas** (1 a 5): lo barata que está frente a su valor justo, exigiendo más descuento
  cuanto más incierto es ese valor. 5 = muy barata; 3 = a su precio; 1 = muy cara.

Son aproximaciones: Morningstar decide el foso con analistas que estudian cada negocio. Aquí
solo hay años de cuentas (normalmente 4-5), así que el foso es «lo que dicen los números».
"""

import statistics
from dataclasses import dataclass, field

from app.analysis.financials import Financials

FINANCIAL_SECTORS = {"Financial Services", "Real Estate"}

# Rentabilidad sobre el capital para hablar de foso (el coste del capital ronda el 8-9 %).
WIDE, NARROW, HURDLE = 0.15, 0.10, 0.08

# Descuento que se exige para dar 5 estrellas, según la incertidumbre (Morningstar usa valores
# parecidos: 20 % con incertidumbre baja… hasta más del 50 % con muy alta).
MARGINS = {"baja": 0.20, "media": 0.30, "alta": 0.40, "muy alta": 0.55}


@dataclass
class Moat:
    level: str | None  # amplio, estrecho, ninguno (None = sin datos suficientes)
    trend: str | None  # mejora, estable, empeora
    measure: str  # ROIC o ROE
    median: float | None
    years: int
    history: list[tuple[int, float]] = field(default_factory=list)  # (año, rentabilidad)
    reasons: list[str] = field(default_factory=list)


@dataclass
class Stars:
    stars: int | None
    uncertainty: str | None
    margin: float | None  # descuento exigido para 5 estrellas
    reasons: list[str] = field(default_factory=list)  # por qué esa incertidumbre
    buy_below: float | None = None  # precio por debajo del cual serían 5 estrellas
    sell_above: float | None = None  # precio por encima del cual sería 1 estrella


def yearly_returns(f: Financials, financial: bool) -> list[tuple[int, float]]:
    """Rentabilidad sobre el capital de cada año (del más antiguo al más reciente)."""
    out = []
    for y in sorted(f.by_year):
        if financial:
            ni, eq = f.get("net_income", y), f.get("equity", y)
            r = ni / eq if ni is not None and eq and eq > 0 else None
        else:
            ebit, tax, ic = f.get("ebit", y), f.get("tax_rate", y), f.get("invested_capital", y)
            tax = min(max(tax, 0.0), 0.5) if tax is not None else 0.25
            r = ebit * (1 - tax) / ic if ebit is not None and ic and ic > 0 else None
        if r is not None and -1 < r < 2:  # fuera de ahí, casi seguro un error de datos
            out.append((y.year, r))
    return out


def _margins(f: Financials) -> list[float]:
    out = []
    for y in sorted(f.by_year):
        op, rev = f.get("operating_income", y), f.get("revenue", y)
        if op is not None and rev and rev > 0:
            out.append(op / rev)
    return out


def moat(f: Financials, sector: str | None, min_years: int = 4) -> Moat:
    financial = sector in FINANCIAL_SECTORS
    measure = "ROE" if financial else "ROIC"
    hist = yearly_returns(f, financial)[-10:]
    values = [r for _, r in hist]
    if len(values) < min_years:
        return Moat(None, None, measure, None, len(values), hist,
                    [f"Hacen falta al menos {min_years} años de cuentas"])  # fmt: skip
    med = statistics.median(values)
    # Los bancos trabajan con mucho apalancamiento: su ROE sale más alto que el ROIC de otras.
    wide, narrow = (WIDE + 0.02, NARROW + 0.02) if financial else (WIDE, NARROW)
    above_narrow = sum(r >= narrow for r in values) / len(values)
    above_hurdle = sum(r >= HURDLE for r in values) / len(values)
    reasons = [f"{measure} mediano de {med:.0%} en {len(values)} años"]

    margins = _margins(f)
    shaky_margins = False
    if len(margins) >= 4 and not financial:
        # Que los márgenes suban mucho no es malo (NVIDIA); lo malo es perderlos.
        shaky_margins = min(margins) < 0 or margins[-1] < 0.6 * max(margins)
        if shaky_margins:
            reasons.append(
                "Ha perdido buena parte de su margen o ha tenido pérdidas de explotación"
            )
    revenue = [v for _, v in f.series("revenue")]
    shrinking = len(revenue) >= 4 and revenue[-1] < 0.85 * revenue[0]
    if shrinking:
        reasons.append("Vende menos que hace unos años")

    if med >= wide and above_narrow >= 0.75 and not shaky_margins and not shrinking:
        level = "amplio"
        reasons.append(f"Por encima del {narrow:.0%} en {above_narrow:.0%} de los años")
    elif med >= narrow and above_hurdle >= 0.6 and not shaky_margins:
        level = "estrecho"
        reasons.append(
            f"Por encima del coste del capital ({HURDLE:.0%}) en {above_hurdle:.0%} de los años"
        )
    else:
        level = "ninguno"
        if med < narrow:
            reasons.append(f"Su rentabilidad no destaca (por debajo del {narrow:.0%})")

    recent, before = values[-2:], values[:-2]
    diff = statistics.fmean(recent) - statistics.fmean(before)
    trend = "mejora" if diff > 0.03 else "empeora" if diff < -0.03 else "estable"
    return Moat(level, trend, measure, med, len(values), hist, reasons)


def uncertainty(fair_values: list[float], metrics: dict, f: Financials) -> tuple[str, list[str]]:
    """Lo difícil que es estimar el valor de la empresa: baja, media, alta o muy alta."""
    points, reasons = 0, []
    if len(fair_values) >= 2 and min(fair_values) > 0:
        ratio = max(fair_values) / min(fair_values)
        if ratio > 2.5:
            points += 2
            reasons.append(
                f"Nuestros modelos de valor justo discrepan mucho (el mayor es {ratio:.1f} veces el menor)"
            )
        elif ratio > 1.6:
            points += 1
            reasons.append("Nuestros modelos de valor justo no coinciden del todo")
    vol = metrics.get("volatility_1y")
    if vol is not None and vol > 0.45:
        points += 2
        reasons.append(f"Su cotización se mueve muchísimo ({vol:.0%} de volatilidad)")
    elif vol is not None and vol > 0.30:
        points += 1
        reasons.append(f"Su cotización se mueve bastante ({vol:.0%} de volatilidad)")
    nd = metrics.get("net_debt_to_ebitda")
    if nd is not None and nd > 3:
        points += 1
        reasons.append(f"Tiene bastante deuda ({nd:.1f} veces su EBITDA)")
    profits = [v for _, v in f.series("net_income")]
    if any(v < 0 for v in profits):
        points += 1
        reasons.append("Ha tenido pérdidas en algún año reciente")
    if len(profits) < 3:
        points += 1
        reasons.append("Hay pocos años de cuentas")
    if not reasons:
        reasons.append("Modelos de acuerdo, cotización tranquila y beneficios estables")
    level = (
        "baja" if points <= 1 else "media" if points <= 3 else "alta" if points <= 5 else "muy alta"
    )
    return level, reasons


def stars(price: float | None, fair: float | None, level: str) -> int | None:
    """De 1 a 5 según el precio frente al valor justo, con más exigencia si es incierto."""
    if not price or not fair or fair <= 0:
        return None
    m = MARGINS[level]
    if price <= fair * (1 - m):
        return 5
    if price <= fair * (1 - m / 3):
        return 4
    if price < fair * (1 + m / 3):
        return 3
    if price < fair * (1 + m):
        return 2
    return 1


def rate(
    price: float | None, fair: float | None, fair_values: list[float], metrics: dict, f: Financials
) -> Stars:
    if len(fair_values) < 2 or not fair:
        return Stars(None, None, None, ["Hacen falta al menos 2 modelos de valor justo"])
    level, reasons = uncertainty(fair_values, metrics, f)
    m = MARGINS[level]
    return Stars(stars(price, fair, level), level, m, reasons, fair * (1 - m), fair * (1 + m))
