"""¿Sirven nuestras puntuaciones? Prueba "en el tiempo" sin hacer trampa.

En cada fecha de formación (30 de abril de cada año) se calculan las puntuaciones usando SOLO
lo que se sabía ese día:
- cuentas de ejercicios cerrados hace al menos 4 meses (las empresas tardan en publicarlas),
- precios hasta ese día.
Después se mira la rentabilidad de los 12 meses siguientes.

La medida principal es el coeficiente de información (IC): correlación de rangos entre la
puntuación y la rentabilidad posterior. 0 = la puntuación no sirve para nada; 0,05-0,10 ya se
considera útil en gestión profesional; por encima de 0,2 sería sospechosamente bueno.
"""

import statistics
from dataclasses import dataclass, replace
from datetime import date, timedelta

from app.analysis.factors import FACTORS, factor_scores
from app.analysis.financials import Financials
from app.analysis.metrics import MarketData, altman_z, fundamental_metrics, piotroski, price_metrics
from app.lab.experiments import Prices, add_years
from app.lab.stats import bootstrap_ci, t_stat

PUBLICATION_LAG_DAYS = 120  # las cuentas anuales se publican, como tarde, ~4 meses después

# Capitalización en euros al formar las carteras
SIZE_BUCKETS = {
    "grandes": (1e9, float("inf")),  # más de 1.000 M€
    "medianas": (3e8, 1e9),
    "pequeñas": (0.0, 3e8),  # menos de 300 M€
}


@dataclass
class Company:
    financials: Financials  # cuentas anuales (en euros)
    sector: str | None
    prices: Prices  # precios ajustados diarios


def financials_as_of(f: Financials, as_of: date) -> Financials:
    """Solo los ejercicios que ya se habían publicado en `as_of`."""
    cutoff = as_of - timedelta(days=PUBLICATION_LAG_DAYS)
    return replace(f, by_year={y: v for y, v in f.by_year.items() if y <= cutoff})


def metrics_as_of(c: Company, as_of: date) -> dict[str, float | None] | None:
    f = financials_as_of(c.financials, as_of)
    price = c.prices.on_or_before(as_of)
    if not f.years or price is None or (as_of - price[0]).days > 10:
        return None
    shares = next((f.get("shares", y) for y in f.years if f.get("shares", y)), None)
    market = MarketData(price=price[1], market_cap=price[1] * shares if shares else None)
    points = [(d, p) for d, p in zip(c.prices.dates, c.prices.values, strict=True) if d <= as_of]
    m = fundamental_metrics(f, market) | price_metrics(points[-6 * 260 :], as_of)
    m["piotroski"] = piotroski(f).score
    m["altman_z"] = altman_z(f, market.market_cap, c.sector).score
    return m


def spearman(x: list[float], y: list[float]) -> float | None:
    """Correlación de rangos: ¿ordenar por x se parece a ordenar por y?"""
    if len(x) < 10:
        return None

    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        for pos, i in enumerate(order):
            r[i] = pos
        return r

    rx, ry = ranks(x), ranks(y)
    return statistics.correlation(rx, ry)


def backtest(
    companies: dict[int, Company], formation_dates: list[date], today: date, quantiles: int = 5
) -> dict:
    keys = ["total", *FACTORS]
    periods, pooled = [], {k: ([], []) for k in keys}
    for start in formation_dates:
        end = min(add_years(start, 1), today)
        if (end - start).days < 90:
            continue  # menos de 3 meses de resultado: no se cuenta
        rows = {}
        for cid, c in companies.items():
            m = metrics_as_of(c, start)
            p0, p1 = c.prices.on_or_before(start), c.prices.on_or_before(end)
            if m is None or p0 is None or p1 is None or p1[0] <= p0[0]:
                continue
            fwd = p1[1] / p0[1] - 1
            if abs(fwd) > 5:  # +500 %: casi seguro un error de datos
                continue
            rows[cid] = (m, fwd)
        if len(rows) < 30:
            continue
        scores = factor_scores({cid: m for cid, (m, _) in rows.items()})
        period = {"start": start, "end": end, "companies": len(rows), "ic": {}, "quantiles": {}}
        for k in keys:
            pairs = []
            for cid, (_, fwd) in rows.items():
                if k == "total":
                    vals = [fs.score for fs in scores[cid].values() if fs.score is not None]
                    s = statistics.fmean(vals) if len(vals) >= 3 else None
                else:
                    s = scores[cid][k].score
                if s is not None:
                    pairs.append((s, fwd))
            if len(pairs) < 20:
                continue
            xs, ys = [s for s, _ in pairs], [r for _, r in pairs]
            period["ic"][k] = spearman(xs, ys)
            pooled[k][0].extend(xs)
            pooled[k][1].extend(ys)
            if k == "total":
                pairs.sort()
                size = len(pairs) / quantiles
                period["quantiles"] = {
                    q + 1: statistics.fmean(
                        r for _, r in pairs[round(q * size) : round((q + 1) * size)]
                    )
                    for q in range(quantiles)
                }
        # Por tamaño: el efecto puede venir solo de empresas pequeñas, donde los precios son
        # menos fiables y comprar o vender no siempre es posible.
        period["ic_by_size"] = {}
        for bucket, (lo, hi) in SIZE_BUCKETS.items():
            pairs = []
            for cid, (m, fwd) in rows.items():
                cap = m.get("market_cap") or 0
                vals = [fs.score for fs in scores[cid].values() if fs.score is not None]
                if lo <= cap < hi and len(vals) >= 3:
                    pairs.append((statistics.fmean(vals), fwd))
            period["ic_by_size"][bucket] = {
                "n": len(pairs),
                "ic": spearman([a for a, _ in pairs], [b for _, b in pairs]),
            }
        periods.append(period)

    summary = {}
    for k in keys:
        ics = [p["ic"][k] for p in periods if p["ic"].get(k) is not None]
        xs, ys = pooled[k]
        summary[k] = {
            "mean_ic": statistics.fmean(ics) if ics else None,
            "positive_periods": sum(i > 0 for i in ics),
            "periods": len(ics),
            "t_stat": t_stat(ics),
            "pooled_ic": spearman(xs, ys),
            "pooled_ci90": _pooled_ci(xs, ys),
        }
    avg_q = {}
    for q in range(1, quantiles + 1):
        vals = [p["quantiles"][q] for p in periods if q in p.get("quantiles", {})]
        avg_q[q] = statistics.fmean(vals) if vals else None
    by_size = {}
    for bucket in SIZE_BUCKETS:
        ics = [
            p["ic_by_size"][bucket]["ic"]
            for p in periods
            if p["ic_by_size"][bucket]["ic"] is not None
        ]
        by_size[bucket] = {
            "mean_ic": statistics.fmean(ics) if ics else None,
            "periods": len(ics),
            "positive_periods": sum(i > 0 for i in ics),
            "min_ic": min(ics) if ics else None,
            "max_ic": max(ics) if ics else None,
        }
    return {
        "periods": periods,
        "summary": summary,
        "avg_quantile_return": avg_q,
        "by_size": by_size,
    }


def _pooled_ci(xs: list[float], ys: list[float]):
    """Intervalo del IC remuestreando empresas-periodo (orientativo)."""
    if len(xs) < 30:
        return None
    pairs = list(zip(xs, ys, strict=True))

    def ic(sample):
        return spearman([a for a, _ in sample], [b for _, b in sample]) or 0.0

    return bootstrap_ci(pairs, stat=ic, trials=400)
