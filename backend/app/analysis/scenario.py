# ruff: noqa: E501 - frases largas en español, más claras en una línea
"""Escenarios propios («narrativas», como en Simply Wall St).

Tú pones tres supuestos sobre los próximos años y Aleph calcula lo que saldría:
1. Cuánto crecerán las ventas cada año.
2. Qué margen neto tendrá al final (qué parte de las ventas queda como beneficio).
3. A qué PER cotizará entonces (cuántas veces su beneficio pagará el mercado).

Beneficio final = ventas finales × margen. Valor final = beneficio × PER. Dividido entre las
acciones, es el precio que tendría. Traído a hoy con la rentabilidad que le pides (9 % por defecto),
es su valor justo según tu escenario; frente al precio de hoy, la rentabilidad anual que sacarías.
"""

import statistics
from dataclasses import dataclass

DEFAULT_RATE = 0.09
DEFAULT_YEARS = 5


@dataclass
class Result:
    revenue: float  # ventas al final
    earnings: float  # beneficio al final
    future_price: float  # precio por acción al final
    fair_value: float  # valor de hoy (precio final descontado)
    annual_return: float | None  # rentabilidad al año comprando al precio de hoy (sin dividendos)
    upside: float | None  # valor justo frente al precio de hoy


def value(revenue: float, shares: float, growth: float, margin: float, pe: float, price: float | None,
          years: int = DEFAULT_YEARS, rate: float = DEFAULT_RATE) -> Result:  # fmt: skip
    rev = revenue * (1 + growth) ** years
    earnings = rev * margin
    future = max(earnings * pe / shares, 0.0)
    fair = future / (1 + rate) ** years
    ret = (future / price) ** (1 / years) - 1 if price and future > 0 else None
    upside = fair / price - 1 if price else None
    return Result(rev, earnings, future, fair, ret, upside)


def _clamp(x: float, lo: float, hi: float) -> float:
    return min(max(x, lo), hi)


def presets(
    metrics: dict, sector_pe: float | None, history_pe: float | None, growth_next: float | None
) -> dict[str, dict]:
    """Tres escenarios de partida (pesimista, base y optimista) a partir de sus números."""
    g = metrics.get("revenue_cagr")
    if growth_next is not None:  # lo que esperan los analistas pesa la mitad
        g = growth_next if g is None else (g + growth_next) / 2
    g = _clamp(g if g is not None else 0.03, -0.05, 0.25)
    m = metrics.get("net_margin")
    m = _clamp(m if m is not None and m > 0 else 0.08, 0.01, 0.6)
    pes = [p for p in (sector_pe, history_pe, metrics.get("pe")) if p and 3 < p < 80]
    pe = _clamp(statistics.median(pes) if pes else 15.0, 6, 40)
    r = lambda x, d=3: round(x, d)  # noqa: E731
    return {
        "pesimista": {
            "revenue_growth": r(g - 0.04),
            "net_margin": r(m * 0.8),
            "exit_pe": r(pe * 0.8, 1),
        },
        "base": {"revenue_growth": r(g), "net_margin": r(m), "exit_pe": r(pe, 1)},
        "optimista": {
            "revenue_growth": r(g + 0.04),
            "net_margin": r(m * 1.15),
            "exit_pe": r(pe * 1.2, 1),
        },
    }


def review(base_revenue: float, growth: float, margin: float, years_elapsed: float,
           revenue_now: float | None, margin_now: float | None) -> list[dict]:  # fmt: skip
    """¿Se está cumpliendo tu escenario? Compara lo que esperabas a estas alturas con lo real."""
    out = []
    if revenue_now is not None and years_elapsed >= 0.5:
        expected = base_revenue * (1 + growth) ** years_elapsed
        real_growth = (
            (revenue_now / base_revenue) ** (1 / years_elapsed) - 1
            if base_revenue > 0 and revenue_now > 0
            else None
        )
        ok = revenue_now >= expected * 0.97
        out.append({
            "label": "Ventas",
            "ok": ok,
            "text": f"Esperabas que crecieran un {growth:.1%} al año; "
            + (f"van a un {real_growth:.1%}." if real_growth is not None else "no hay datos comparables."),
        })  # fmt: skip
    if margin_now is not None:
        out.append(
            {
                "label": "Margen",
                "ok": margin_now >= margin * 0.9,
                "text": f"Esperabas llegar a un margen del {margin:.1%}; ahora es del {margin_now:.1%}.",
            }
        )
    return out
