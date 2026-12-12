# ruff: noqa: E501 - frases largas en español
"""¿Sirven el foso y las estrellas? Prueba «en el tiempo» sin hacer trampa.

Cada 30 de abril se calculan el foso, la incertidumbre y las estrellas de cada empresa con SOLO
lo que se sabía ese día (cuentas ya publicadas y precios hasta esa fecha) y se mira qué hizo la
cotización en los 12 meses siguientes:
- ¿Las de foso amplio lo hicieron mejor que las sin foso?
- ¿Las de 5 estrellas (baratas exigiendo margen) mejor que las de 1 (caras)?

Diferencias con el de hoy: la fuente gratuita solo da 4-5 años de cuentas, así que en el pasado
hay menos años; aquí basta con 3 para el foso. Y no entra el precio objetivo de los analistas.
"""

import statistics
from datetime import date

from app.analysis import moat
from app.analysis.insights import fair_value, sector_medians
from app.lab.experiments import add_years
from app.lab.fair_value_backtest import _as_of
from app.lab.scores_backtest import Company, financials_as_of, spearman
from app.lab.stats import t_stat

MOATS = ("amplio", "estrecho", "ninguno")
STARS = (5, 4, 3, 2, 1)


def _stats(rets: list[float], excess: list[float]) -> dict:
    return {
        "n": len(rets),
        "mean": statistics.fmean(rets) if rets else None,
        "median": statistics.median(rets) if rets else None,
        "excess": statistics.fmean(excess) if excess else None,
    }


def backtest(companies: dict[int, Company], formation_dates: list[date], today: date) -> dict:
    periods = []
    pooled: dict = {g: [] for g in MOATS + STARS}
    pooled_excess: dict = {g: [] for g in MOATS + STARS}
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
            v.financials = financials_as_of(c.financials, start)
            views[cid], fwd[cid] = v, r
        if len(views) < 30:
            continue
        by_sector: dict = {}
        for v in views.values():
            by_sector.setdefault(v.profile.sector, []).append(v)
        medians = {s: sector_medians(g) for s, g in by_sector.items()}
        market = statistics.median(fwd.values())

        moat_rows, star_rows = [], []  # (grupo, rentabilidad)
        for cid, v in views.items():
            level = moat.moat(v.financials, v.profile.sector, min_years=3).level
            if level:
                moat_rows.append((level, fwd[cid]))
            fv = fair_value(v, medians.get(v.profile.sector, {}))
            rated = moat.rate(
                fv.price, fv.value, [m.value for m in fv.models], v.metrics, v.financials
            )
            if rated.stars:
                star_rows.append((rated.stars, fwd[cid]))
        if len(moat_rows) < 20 and len(star_rows) < 20:
            continue
        period = {
            "start": start,
            "end": end,
            "companies": len(views),
            "ic": spearman([s for s, _ in star_rows], [r for _, r in star_rows])
            if len(star_rows) >= 20
            else None,
            "groups": {},
        }
        for g, rows in [(g, moat_rows) for g in MOATS] + [(g, star_rows) for g in STARS]:
            rets = [r for k, r in rows if k == g]
            period["groups"][str(g)] = {
                "n": len(rets),
                "mean": statistics.fmean(rets) if rets else None,
            }
            pooled[g].extend(rets)
            pooled_excess[g].extend(r - market for r in rets)
        periods.append(period)

    def spreads(a, b):
        out = []
        for p in periods:
            x, y = p["groups"][a]["mean"], p["groups"][b]["mean"]
            if (
                x is not None
                and y is not None
                and p["groups"][a]["n"] >= 5
                and p["groups"][b]["n"] >= 5
            ):
                out.append(x - y)
        return out

    moat_spread, star_spread = spreads("amplio", "ninguno"), spreads("5", "1")
    ics = [p["ic"] for p in periods if p["ic"] is not None]
    return {
        "periods": periods,
        "summary": {
            "moat_spread": statistics.fmean(moat_spread) if moat_spread else None,
            "moat_spread_positive": sum(s > 0 for s in moat_spread),
            "moat_periods": len(moat_spread),
            "stars_ic": statistics.fmean(ics) if ics else None,
            "stars_t": t_stat(ics),
            "stars_ic_positive": sum(i > 0 for i in ics),
            "stars_periods": len(ics),
            "stars_spread": statistics.fmean(star_spread) if star_spread else None,
            "stars_spread_positive": sum(s > 0 for s in star_spread),
            "stars_spread_periods": len(star_spread),
        },
        "groups": {str(g): _stats(pooled[g], pooled_excess[g]) for g in MOATS + STARS},
    }
