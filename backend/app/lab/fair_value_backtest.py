"""¿Acierta el valor justo? Prueba "en el tiempo" sin hacer trampa.

En cada fecha de formación (30 de abril de cada año) se calcula el valor justo de cada empresa
con SOLO lo que se sabía ese día (cuentas ya publicadas y precios hasta esa fecha) y se mira qué
hizo la cotización en los 12 meses siguientes:
- ¿Las que salían "infravaloradas" subieron más que las "sobrevaloradas"?
- ¿Cuántas veces una infravalorada lo hizo mejor que la mitad de su mercado?

Diferencias con el valor justo de hoy: no entra el precio objetivo de los analistas (no hay su
historia) y el PER "de su historia" solo usa los años que ya existían entonces.
"""

import statistics
from dataclasses import dataclass, field
from datetime import date
from types import SimpleNamespace

from app.analysis.history import compare_with_history, valuation_by_year
from app.analysis.insights import fair_value, sector_medians
from app.lab.experiments import add_years
from app.lab.scores_backtest import Company, financials_as_of, metrics_as_of, spearman
from app.lab.stats import t_stat

GROUPS = ("infravalorada", "cerca de su valor justo", "sobrevalorada")


@dataclass
class Period:
    start: date
    end: date
    companies: int
    ic: float | None
    groups: dict[str, dict] = field(default_factory=dict)
    hit_rate: float | None = None  # % de infravaloradas que batieron a la mediana del mercado


def _as_of(cid: int, c: Company, start: date):
    """Lo que el valor justo necesita de una empresa, tal y como se veía en `start`."""
    m = metrics_as_of(c, start)
    price = c.prices.on_or_before(start)
    if m is None or price is None:
        return None
    f = financials_as_of(c.financials, start)
    points = [(d, p) for d, p in zip(c.prices.dates, c.prices.values, strict=True) if d <= start]
    history = compare_with_history(m, valuation_by_year(f, points))
    return SimpleNamespace(
        id=cid,
        metrics=m,
        snapshot=SimpleNamespace(price=price[1], target_mean=None, analyst_count=0),
        profile=SimpleNamespace(sector=c.sector),
        valuation_vs_history=history,
    )


def backtest(companies: dict[int, Company], formation_dates: list[date], today: date) -> dict:
    periods: list[Period] = []
    pooled: dict[str, list[float]] = {g: [] for g in GROUPS}
    pooled_excess: dict[str, list[float]] = {g: [] for g in GROUPS}
    for start in formation_dates:
        end = min(add_years(start, 1), today)
        if (end - start).days < 90:
            continue
        views, fwd = {}, {}
        for cid, c in companies.items():
            v = _as_of(cid, c, start)
            p0, p1 = c.prices.on_or_before(start), c.prices.on_or_before(end)
            if v is None or p0 is None or p1 is None or p1[0] <= p0[0]:
                continue
            r = p1[1] / p0[1] - 1
            if abs(r) > 5:  # +500 %: casi seguro un error de datos
                continue
            views[cid], fwd[cid] = v, r
        if len(views) < 30:
            continue
        by_sector: dict[str | None, list] = {}
        for v in views.values():
            by_sector.setdefault(v.profile.sector, []).append(v)
        medians = {s: sector_medians(peers) for s, peers in by_sector.items()}
        market = statistics.median(fwd.values())

        rows = []  # (potencial, veredicto, rentabilidad)
        for cid, v in views.items():
            fv = fair_value(v, medians.get(v.profile.sector, {}))
            if fv.upside is None or fv.verdict is None:
                continue
            upside = min(fv.upside, 3.0)  # +300 % como tope: no deja que un dato raro domine
            rows.append((upside, fv.verdict, fwd[cid]))
        if len(rows) < 20:
            continue
        ic = spearman([u for u, _, _ in rows], [r for *_, r in rows])
        period = Period(start, end, len(rows), ic)
        for g in GROUPS:
            rets = [r for _, verdict, r in rows if verdict == g]
            period.groups[g] = {
                "n": len(rets),
                "mean": statistics.fmean(rets) if rets else None,
                "median": statistics.median(rets) if rets else None,
            }
            pooled[g].extend(rets)
            pooled_excess[g].extend(r - market for r in rets)
        cheap = [r for _, verdict, r in rows if verdict == "infravalorada"]
        period.hit_rate = sum(r > market for r in cheap) / len(cheap) if cheap else None
        periods.append(period)

    ics = [p.ic for p in periods if p.ic is not None]
    hits = [p.hit_rate for p in periods if p.hit_rate is not None]
    cheap_minus_dear = [
        p.groups["infravalorada"]["mean"] - p.groups["sobrevalorada"]["mean"]
        for p in periods
        if p.groups["infravalorada"]["mean"] is not None
        and p.groups["sobrevalorada"]["mean"] is not None
    ]
    return {
        "periods": [p.__dict__ for p in periods],
        "summary": {
            "mean_ic": statistics.fmean(ics) if ics else None,
            "positive_periods": sum(i > 0 for i in ics),
            "periods": len(ics),
            "t_stat": t_stat(ics),
            "hit_rate": statistics.fmean(hits) if hits else None,
            "spread": statistics.fmean(cheap_minus_dear) if cheap_minus_dear else None,
            "spread_positive": sum(s > 0 for s in cheap_minus_dear),
        },
        "groups": {
            g: {
                "n": len(pooled[g]),
                "mean": statistics.fmean(pooled[g]) if pooled[g] else None,
                "excess": statistics.fmean(pooled_excess[g]) if pooled_excess[g] else None,
            }
            for g in GROUPS
        },
    }
