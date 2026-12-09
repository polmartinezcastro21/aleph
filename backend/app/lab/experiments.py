"""Experimentos del laboratorio, como funciones puras (reciben precios, devuelven resultados).

Todas las rentabilidades a varios años se dan ANUALIZADAS (media por año), para poder comparar
horizontes distintos. Las de un año o menos, tal cual.
"""

import statistics
from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import date

from app.lab.stats import bootstrap_ci, random_baseline_pvalue, summarize, t_stat

Series = list[tuple[date, float]]


def add_years(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:  # 29 de febrero
        return d.replace(year=d.year + years, day=28)


def add_months(d: date, months: int) -> date:
    m = d.month - 1 + months
    y = d.year + m // 12
    m = m % 12 + 1
    return date(y, m, min(d.day, 28))


class Prices:
    """Precios con búsqueda rápida por fecha."""

    def __init__(self, points: Series):
        points = sorted(p for p in points if p[1] > 0)
        self.dates = [d for d, _ in points]
        self.values = [p for _, p in points]

    def on_or_before(self, d: date) -> tuple[date, float] | None:
        i = bisect_right(self.dates, d)
        return (self.dates[i - 1], self.values[i - 1]) if i else None

    def on_or_after(self, d: date) -> tuple[date, float] | None:
        i = bisect_left(self.dates, d)
        return (self.dates[i], self.values[i]) if i < len(self.dates) else None

    def forward_return(self, d: date, years: int) -> float | None:
        """Rentabilidad anualizada invirtiendo el día `d` durante `years` años."""
        start = self.on_or_after(d)
        target = add_years(d, years)
        if start is None or not self.dates or self.dates[-1] < target:
            return None
        end = self.on_or_before(target)
        total = end[1] / start[1]
        return total ** (1 / years) - 1 if years > 1 else total - 1

    def month_starts(self) -> list[date]:
        """Primer día con cotización de cada mes."""
        out, seen = [], set()
        for d in self.dates:
            if (d.year, d.month) not in seen:
                seen.add((d.year, d.month))
                out.append(d)
        return out

    def month_ends(self) -> list[tuple[date, float]]:
        last = {}
        for d, p in zip(self.dates, self.values, strict=True):
            last[(d.year, d.month)] = (d, p)
        return [last[k] for k in sorted(last)]


# ---------------------------------------------------------------------------
# 1. Después de una caída
# ---------------------------------------------------------------------------


def drawdown_episodes(points: Series, threshold: float) -> list[dict]:
    """Cada vez que el precio cae `threshold` (p. ej. -0,20) desde su máximo.

    Un episodio termina cuando se recupera el máximo anterior; hasta entonces no se cuenta
    otro (si no, una misma crisis contaría muchas veces).
    """
    episodes = []
    peak_date, peak = points[0]
    current = None
    for d, p in points:
        if p >= peak:
            if current is not None:
                current["recovered"] = d
                episodes.append(current)
                current = None
            peak, peak_date = p, d
            continue
        if current is None and p / peak - 1 <= threshold:
            current = {
                "date": d,
                "price": p,
                "peak_date": peak_date,
                "peak": peak,
                "bottom": p,
                "bottom_date": d,
                "recovered": None,
            }
        if current is not None and p < current["bottom"]:
            current["bottom"], current["bottom_date"] = p, d
    if current is not None:
        episodes.append(current)
    return episodes


def after_drawdown(points: Series, threshold: float, horizons=(1, 3, 5)) -> dict:
    """¿Qué rentabilidad hubo después de caer `threshold` desde máximos, frente a cualquier día?"""
    prices = Prices(points)
    episodes = drawdown_episodes(list(zip(prices.dates, prices.values, strict=True)), threshold)
    baseline_dates = prices.month_starts()
    result = {"episodes": [], "horizons": {}}
    for e in episodes:
        result["episodes"].append(
            {
                "date": e["date"],
                "peak_date": e["peak_date"],
                "further_fall": e["bottom"] / e["price"] - 1,  # cuánto cayó aún después
                "bottom_date": e["bottom_date"],
                "recovered": e["recovered"],
                "days_to_recover": (e["recovered"] - e["peak_date"]).days
                if e["recovered"]
                else None,
                "forward": {h: prices.forward_return(e["date"], h) for h in horizons},
            }
        )
    for h in horizons:
        after = [x["forward"][h] for x in result["episodes"] if x["forward"][h] is not None]
        base = [r for d in baseline_dates if (r := prices.forward_return(d, h)) is not None]
        observed = statistics.median(after) if after else None
        result["horizons"][h] = {
            "after_drop": summarize(after),
            "any_day": summarize(base),
            # ¿Elegir tantas fechas al azar da un resultado igual o mejor?
            "p_value": (
                random_baseline_pvalue(observed, base, len(after)) if observed is not None else None
            ),
        }
    return result


# ---------------------------------------------------------------------------
# 2. ¿Cuánto tiempo hay que aguantar?
# ---------------------------------------------------------------------------


def holding_periods(points: Series, horizons=(1, 3, 5, 10, 15, 20)) -> dict:
    """Rentabilidad anualizada según cuántos años mantienes, empezando en cada mes posible."""
    prices = Prices(points)
    starts = prices.month_starts()
    out = {}
    for h in horizons:
        pairs = [(d, r) for d in starts if (r := prices.forward_return(d, h)) is not None]
        if not pairs:
            continue
        worst = min(pairs, key=lambda x: x[1])
        best = max(pairs, key=lambda x: x[1])
        out[h] = summarize([r for _, r in pairs]) | {
            "worst_start": worst[0],
            "best_start": best[0],
        }
    return out


# ---------------------------------------------------------------------------
# 3. ¿Todo de golpe o poco a poco?
# ---------------------------------------------------------------------------


def lump_vs_dca(points: Series, spread_months: int = 12, horizon_years: int = 10) -> dict:
    """Invertir todo el primer día frente a repartirlo en `spread_months` meses.

    El dinero que espera para invertirse no rinde nada (en la realidad rendiría algo en una
    cuenta, lo que favorecería un poco a "poco a poco").
    """
    prices = Prices(points)
    rows = []
    for s in prices.month_starts():
        end_target = add_years(s, horizon_years)
        if prices.dates[-1] < end_target:
            break
        end = prices.on_or_before(end_target)[1]
        lump = end / prices.on_or_after(s)[1]
        buys = [prices.on_or_after(add_months(s, i)) for i in range(spread_months)]
        if any(b is None for b in buys):
            break
        dca = sum(end / b[1] for b in buys) / spread_months
        rows.append(
            {"start": s, "lump": lump - 1, "dca": dca - 1, "lump_advantage": lump / dca - 1}
        )
    adv = [r["lump_advantage"] for r in rows]
    return {
        "cases": len(rows),
        "lump_wins": sum(a > 0 for a in adv) / len(adv) if adv else None,
        "advantage": summarize(adv),
        "series": [{"start": r["start"], "lump_advantage": r["lump_advantage"]} for r in rows],
        "worst_for_lump": min(rows, key=lambda r: r["lump_advantage"]) if rows else None,
    }


# ---------------------------------------------------------------------------
# 4. Estacionalidad: ¿hay meses mejores? ¿"Vende en mayo y vete"?
# ---------------------------------------------------------------------------

MONTHS_ES = [
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
]


def seasonality(points: Series) -> dict:
    ends = Prices(points).month_ends()
    by_month: dict[int, list[float]] = defaultdict(list)
    returns_by_ym = {}
    for (_d0, p0), (d1, p1) in zip(ends, ends[1:], strict=False):
        r = p1 / p0 - 1
        by_month[d1.month].append(r)
        returns_by_ym[(d1.year, d1.month)] = r
    months = []
    for m in range(1, 13):
        v = by_month.get(m, [])
        months.append({"month": m, "name": MONTHS_ES[m - 1], **summarize(v), "t_stat": t_stat(v)})

    # "Sell in May": de noviembre a abril frente a de mayo a octubre, año a año.
    diffs, years = [], sorted({y for y, _ in returns_by_ym})
    for y in years:
        winter = [returns_by_ym.get((y - 1, m)) for m in (11, 12)] + [
            returns_by_ym.get((y, m)) for m in (1, 2, 3, 4)
        ]
        summer = [returns_by_ym.get((y, m)) for m in range(5, 11)]
        if None in winter or None in summer:
            continue
        w = _compound(winter)
        s = _compound(summer)
        diffs.append({"year": y, "winter": w, "summer": s, "diff": w - s})
    d = [x["diff"] for x in diffs]
    return {
        "months": months,
        "sell_in_may": {
            "years": diffs,
            "mean_winter": statistics.fmean([x["winter"] for x in diffs]) if diffs else None,
            "mean_summer": statistics.fmean([x["summer"] for x in diffs]) if diffs else None,
            "winter_better": sum(x > 0 for x in d) / len(d) if d else None,
            "t_stat": t_stat(d),
            "ci90": bootstrap_ci(d),
        },
    }


def _compound(returns: list[float]) -> float:
    total = 1.0
    for r in returns:
        total *= 1 + r
    return total - 1


# ---------------------------------------------------------------------------
# 5. Momento: ¿las acciones que más han subido siguen subiendo?
# ---------------------------------------------------------------------------


def momentum_backtest(
    stocks: dict[int, Series],
    lookback: int = 12,
    skip: int = 1,
    quantile: float = 0.2,
    min_stocks: int = 20,
    cost: float = 0.0,
) -> dict:
    """Cada mes: comprar el 20 % de acciones que más subieron en los últimos 12 meses (sin
    contar el último) y comparar el mes siguiente con el 20 % que menos subió.

    Sesgo de supervivencia: solo tenemos las empresas que cotizan HOY. Las que quebraron o
    dejaron de cotizar no están, y eso hace que el pasado parezca mejor de lo que fue.

    `cost` es lo que cuesta cada compra o venta (comisión + diferencia entre precio de compra y
    de venta), p. ej. 0,0025 = 0,25 %. Cada mes se cambia parte del grupo: se paga al vender
    las que salen y al comprar las que entran.
    """
    monthly = {
        k: dict(((d.year, d.month), p) for d, p in Prices(s).month_ends())
        for k, s in stocks.items()
    }
    all_months = sorted({m for prices in monthly.values() for m in prices})
    top, bottom, everyone, dates, sizes, turnovers = [], [], [], [], [], []
    held: set = set()
    for i in range(lookback, len(all_months) - 1):
        t, nxt = all_months[i], all_months[i + 1]
        start, last = all_months[i - lookback], all_months[i - skip]
        scored = []
        for key, p in monthly.items():
            if all(m in p for m in (start, last, t, nxt)):
                fwd = p[nxt] / p[t] - 1
                if abs(fwd) > 3:  # +300 % en un mes: casi seguro un error de datos
                    continue
                scored.append((p[last] / p[start] - 1, fwd, key))
        if len(scored) < min_stocks:
            continue
        scored.sort(key=lambda x: x[0])
        n = max(1, int(len(scored) * quantile))
        bottom.append(statistics.fmean(f for _, f, _ in scored[:n]))
        new = {k for _, _, k in scored[-n:]}
        # Parte del grupo que hay que cambiar este mes (la primera vez, comprarlo todo).
        turnover = 1.0 if not held else 1 - len(new & held) / n
        held = new
        turnovers.append(turnover)
        top.append(statistics.fmean(f for _, f, _ in scored[-n:]) - 2 * turnover * cost)
        everyone.append(statistics.fmean(f for _, f, _ in scored))
        dates.append(date(nxt[0], nxt[1], 1))
        sizes.append(len(scored))

    def annual(rets):  # rentabilidad anual media a partir de rentabilidades mensuales
        return (1 + _compound(rets)) ** (12 / len(rets)) - 1 if rets else None

    spread = [a - b for a, b in zip(top, bottom, strict=True)]
    curves, acc = [], {"top": 1.0, "bottom": 1.0, "all": 1.0}
    for d, a, b, c in zip(dates, top, bottom, everyone, strict=True):
        acc = {
            "top": acc["top"] * (1 + a),
            "bottom": acc["bottom"] * (1 + b),
            "all": acc["all"] * (1 + c),
        }
        curves.append({"date": d, **acc})
    return {
        "months": len(top),
        "avg_stocks": statistics.fmean(sizes) if sizes else None,
        "annual_top": annual(top),
        "annual_bottom": annual(bottom),
        "annual_all": annual(everyone),
        "top_beats_bottom": sum(s > 0 for s in spread) / len(spread) if spread else None,
        "cost": cost,
        "avg_turnover": statistics.fmean(turnovers) if turnovers else None,
        "t_stat": t_stat(spread),
        "ci90_monthly_spread": bootstrap_ci(spread),
        "curves": curves,
    }
