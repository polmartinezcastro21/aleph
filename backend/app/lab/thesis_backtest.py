"""¿Sirve la Prueba de la tesis? Prueba «en el tiempo» sin hacer trampa.

Cada 30 de abril se aplica la Prueba de la tesis a cada empresa con SOLO lo que se sabía ese
día (cuentas ya publicadas y precios hasta esa fecha) y se mira qué hizo la cotización en los
12 meses siguientes, según el veredicto: ¿las de «Señales de peligro» lo hicieron peor que las
de «Números sólidos»?

No entra la pregunta de los analistas (no hay su historia).
"""

import statistics
from datetime import date
from types import SimpleNamespace

from app.analysis import thesis
from app.analysis.insights import sector_medians
from app.analysis.metrics import altman_z
from app.analysis.reliability import beneish
from app.lab.experiments import add_years
from app.lab.scores_backtest import Company, financials_as_of, metrics_as_of, spearman
from app.lab.stats import t_stat

VERDICTS = ("Números sólidos", "Mixta", "Empresa de historia", "Señales de peligro")


def _as_of(c: Company, start: date):
    m = metrics_as_of(c, start)
    if m is None:
        return None
    f = financials_as_of(c.financials, start)
    return SimpleNamespace(
        metrics=m,
        financials=f,
        altman=altman_z(f, m.get("market_cap"), c.sector),
        beneish=beneish(f, c.sector),
        analysts={"analyst_count": None},
        profile=SimpleNamespace(sector=c.sector),
    )


def backtest(companies: dict[int, Company], formation_dates: list[date], today: date) -> dict:
    periods = []
    pooled: dict[str, list[float]] = {v: [] for v in VERDICTS}
    pooled_excess: dict[str, list[float]] = {v: [] for v in VERDICTS}
    for start in formation_dates:
        end = min(add_years(start, 1), today)
        if (end - start).days < 90:
            continue
        views, fwd = {}, {}
        for cid, c in companies.items():
            v = _as_of(c, start)
            p0, p1 = c.prices.on_or_before(start), c.prices.on_or_before(end)
            if v is None or p0 is None or p1 is None or p1[0] <= p0[0]:
                continue
            r = p1[1] / p0[1] - 1
            if abs(r) > 5:  # +500 %: casi seguro un error de datos
                continue
            views[cid], fwd[cid] = v, r
        if len(views) < 30:
            continue
        by_sector: dict = {}
        for v in views.values():
            by_sector.setdefault(v.profile.sector, []).append(v)
        medians = {s: sector_medians(g) for s, g in by_sector.items()}
        market = statistics.median(fwd.values())

        rows = []  # (nota = bien − mal, veredicto, rentabilidad)
        for cid, v in views.items():
            qs = thesis.questions(v, medians.get(v.profile.sector, {}))
            known = [q for q in qs if q.status != thesis.NA]
            if len(known) < 6:
                continue
            verdict = thesis.verdict(qs, v.metrics.get("return_12m"))
            rows.append((verdict.ok - verdict.bad, verdict.label, fwd[cid]))
        if len(rows) < 20:
            continue
        period = {
            "start": start,
            "end": end,
            "companies": len(rows),
            "ic": spearman([s for s, _, _ in rows], [r for *_, r in rows]),
            "groups": {},
        }
        for g in VERDICTS:
            rets = [r for _, label, r in rows if label == g]
            period["groups"][g] = {"n": len(rets), "mean": statistics.fmean(rets) if rets else None}
            pooled[g].extend(rets)
            pooled_excess[g].extend(r - market for r in rets)
        periods.append(period)

    ics = [p["ic"] for p in periods if p["ic"] is not None]
    spreads = [
        p["groups"]["Números sólidos"]["mean"] - p["groups"]["Señales de peligro"]["mean"]
        for p in periods
        if p["groups"]["Números sólidos"]["mean"] is not None
        and p["groups"]["Señales de peligro"]["mean"] is not None
    ]
    danger = pooled_excess["Señales de peligro"]
    return {
        "periods": periods,
        "summary": {
            "mean_ic": statistics.fmean(ics) if ics else None,
            "positive_periods": sum(i > 0 for i in ics),
            "periods": len(ics),
            "t_stat": t_stat(ics),
            "spread": statistics.fmean(spreads) if spreads else None,
            "spread_positive": sum(s > 0 for s in spreads),
            "spread_periods": len(spreads),
            # De las de «Señales de peligro», cuántas lo hicieron peor que la mitad del mercado.
            "danger_underperform": sum(x < 0 for x in danger) / len(danger) if danger else None,
        },
        "groups": {
            g: {
                "n": len(pooled[g]),
                "mean": statistics.fmean(pooled[g]) if pooled[g] else None,
                "median": statistics.median(pooled[g]) if pooled[g] else None,
                "excess": statistics.fmean(pooled_excess[g]) if pooled_excess[g] else None,
            }
            for g in VERDICTS
        },
    }
