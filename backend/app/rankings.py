"""Rankings y comparador: las mismas cifras para acciones, ETFs y fondos.

Todo lo que sale del precio (rentabilidad, volatilidad, peor caída, Sharpe) se calcula igual
para cualquier inversión, así se pueden comparar entre sí. Además, cada tipo añade lo suyo:
las acciones, su valor justo, salud, PER y dividendo; los fondos y ETFs, su comisión y lo que
se dejan frente al índice.

El orden de los rankings (qué pesa más) se decide en la app, para poder cambiarlo al momento.
"""

import time
from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analysis import thesis
from app.analysis.service import analyze_universe
from app.funds import metrics as fm
from app.funds.catalog import CATEGORIES
from app.funds.service import fund_metrics, risk_free_rate
from app.models import FundProfile, Instrument, InstrumentType, Price
from app.risk import risk_class

STOCK_UNIVERSES = {"es": "España", "eu": "Europa", "us": "EE. UU.", "mine": "Añadidas por mí"}


def price_stats(points: fm.Series, rf3: float, today: date) -> dict:
    """Cifras que salen solo del precio, iguales para cualquier inversión."""
    r3 = fm.annualized_return(points, 3, today)
    vol3 = fm.volatility(points, 3, today)
    since5 = today - timedelta(days=round(5 * 365.25))
    dd = fm.max_drawdown([p for p in points if p[0] >= since5])
    r5 = fm.annualized_return(points, 5, today)
    # Más del 100 % al año durante varios años es casi siempre un error de la fuente (splits o
    # cambios de cotización mal ajustados): mejor sin dato que con uno falso.
    r3 = r3 if r3 is None or r3 < 1 else None
    r5 = r5 if r5 is None or r5 < 1 else None
    return {
        "return_1y": fm.annualized_return(points, 1, today),
        "return_3y": r3,
        "return_5y": r5,
        "volatility_3y": vol3,
        "risk_class": risk_class(vol3),
        "max_drawdown_5y": dd.depth if dd else None,
        "sharpe_3y": fm.sharpe(r3, vol3, rf3),
    }


def recent_series(session: Session, ids: list[int], today: date) -> dict[int, fm.Series]:
    """Precios ajustados de los últimos 6 años (no hace falta más y así va rápido)."""
    rows = session.execute(
        select(Price.instrument_id, Price.date, func.coalesce(Price.adj_close, Price.close))
        .where(Price.instrument_id.in_(ids), Price.date >= today - timedelta(days=6 * 366))
        .order_by(Price.instrument_id, Price.date)
    )
    out: dict[int, fm.Series] = defaultdict(list)
    for inst, d, price in rows:
        out[inst].append((d, float(price)))
    return out


def _num(v) -> float | None:
    return float(v) if v is not None else None


def assets(session: Session, today: date | None = None) -> list[dict]:
    """Todas las inversiones con sus cifras comparables."""
    from app.api.analysis import universe_insights  # evita una importación circular

    today = today or date.today()
    rf3 = risk_free_rate(session, 3, today)
    out: list[dict] = []

    # Acciones de los tres universos (una empresa puede estar en varios: se cuenta una vez).
    seen: set[int] = set()
    stocks: dict[int, tuple[object, object, str]] = {}
    for code, region in STOCK_UNIVERSES.items():
        analyses = analyze_universe(session, code)
        ins, medians = universe_insights(analyses)
        for iid, a in analyses.items():
            if iid not in seen:
                seen.add(iid)
                sector = a.profile.sector if a.profile else None
                verdict = thesis.verdict(
                    thesis.questions(a, medians.get(sector, {})), a.metrics.get("return_12m")
                )
                stocks[iid] = (a, ins.get(iid), region, verdict)
    series = recent_series(session, list(stocks), today)
    for iid, (a, ins, region, verdict) in stocks.items():
        inst, m = a.instrument, a.metrics
        points = series.get(iid, [])
        if len(points) < 260:  # menos de un año de precios: no se puede comparar
            continue
        out.append({
            "id": iid,
            "kind": "stock",
            "name": inst.name,
            "ticker": inst.ticker,
            "group": region,
            "sector": a.profile.sector if a.profile else None,
            "stats": price_stats(points, rf3, today) | {
                "fair_upside": ins.fair.upside if ins else None,
                "health": ins.health if ins else None,
                "pe": m.get("pe"),
                "dividend_yield": m.get("dividend_yield"),
                "roic": m.get("roic"),
                "revenue_growth": m.get("revenue_cagr"),
                "market_cap": m.get("market_cap"),
                "quality": (a.factors.get("quality").score if a.factors.get("quality") else None),
                # Prueba de la tesis: preguntas que salen bien menos las que salen mal.
                "thesis_score": verdict.ok - verdict.bad,
            },
            "thesis": verdict.label,
            "data_quality": a.data_quality["level"],
        })  # fmt: skip

    # Fondos y ETFs (con su comisión y lo que se dejan frente al índice que copian).
    funds = list(
        session.execute(
            select(Instrument, FundProfile).join(
                FundProfile, FundProfile.instrument_id == Instrument.id
            )
        ).all()
    )
    ids = {i.id for i, _ in funds} | {p.benchmark_id for _, p in funds if p.benchmark_id}
    fseries = recent_series(session, list(ids), today)
    for inst, p in funds:
        points = fseries.get(inst.id, [])
        if len(points) < 260:
            continue
        bench = fseries.get(p.benchmark_id) if p.benchmark_id else None
        extra = fund_metrics(points, bench, rf3, today)
        out.append({
            "id": inst.id,
            "kind": "etf" if inst.type == InstrumentType.ETF else "fund",
            "name": inst.name,
            "ticker": inst.ticker,
            "group": CATEGORIES.get(p.category, (p.category, None))[0],
            "sector": None,
            "stats": price_stats(points, rf3, today) | {
                "ter": _num(p.expense_ratio) / 100 if p.expense_ratio is not None else None,
                "tracking_difference": extra.get("tracking_difference"),
            },
            "data_quality": "alta",
        })  # fmt: skip
    return out


_cache: tuple[float, list[dict]] | None = None
CACHE_SECONDS = 3600


def cached_assets(session: Session) -> list[dict]:
    global _cache
    if _cache and time.monotonic() - _cache[0] < CACHE_SECONDS:
        return _cache[1]
    data = assets(session)
    _cache = (time.monotonic(), data)
    return data
