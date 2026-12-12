"""API del Centro de análisis."""

import statistics
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.analysis import custom, estimates, insights, service, thesis
from app.analysis.definitions import METRICS, STATEMENT_ROWS
from app.analysis.factors import FACTOR_LABELS, FACTORS
from app.analysis.metrics import ScoreResult
from app.analysis.reliability import Check, reliability_summary
from app.api.deps import SessionDep
from app.models import Instrument, UniverseMember

router = APIRouter(prefix="/api/analysis", tags=["análisis"])

# Métricas que se envían en la tabla del buscador (la ficha las envía todas).
SCREENER_METRICS = [
    "market_cap",
    "pe",
    "ev_to_ebitda",
    "price_to_book",
    "fcf_yield",
    "dividend_yield",
    "roe",
    "roic",
    "operating_margin",
    "revenue_cagr",
    "net_debt_to_ebitda",
    "return_12m",
    "volatility_1y",
    "max_drawdown_5y",
]


def _num(x):
    # Los decimales exactos de la base de datos (Decimal) se envían como número, no como texto.
    if isinstance(x, Decimal):
        x = float(x)
    return round(x, 6) if isinstance(x, float) else x


def _score(r: ScoreResult) -> dict:
    return {
        "score": _num(r.score),
        "max_score": r.max_score,
        "evaluated": r.evaluated,
        "zone": r.zone,
        "note": r.note,
        "criteria": [{"name": c.name, "passed": c.passed, "detail": c.detail} for c in r.criteria],
    }


def _row(a: service.CompanyAnalysis, ins: insights.Insights | None = None) -> dict:
    p, s = a.profile, a.snapshot
    q = a.data_quality
    return {
        "fair_upside": _num(ins.fair.upside) if ins and len(ins.fair.models) >= 2 else None,
        "health": ins.health if ins else None,
        "stars": ins.stars.stars if ins and ins.stars else None,
        "moat": ins.moat.level if ins and ins.moat else None,
        "id": a.instrument.id,
        "ticker": a.instrument.ticker,
        "name": a.instrument.name,
        "sector": p.sector if p else None,
        "industry": p.industry if p else None,
        "country": p.country if p else None,
        "price": float(s.price) if s and s.price is not None else None,
        "currency": a.instrument.currency or "EUR",
        "metrics": {m: _num(a.metrics.get(m)) for m in SCREENER_METRICS},
        "piotroski": a.piotroski.score,
        "altman": _num(a.altman.score),
        "altman_zone": a.altman.zone,
        "analysts": {k: _num(v) for k, v in a.analysts.items()},
        "factors": {f: _num(fs.score) for f, fs in a.factors.items()},
        "data_quality": {"score": q["score"], "level": q["level"]},
        "beneish": _num(a.beneish.score) if a.beneish else None,
        "beneish_zone": a.beneish.zone if a.beneish else None,
        "alerts": a.alerts,
    }


def _check(c: Check) -> dict:
    return {
        "name": c.name,
        "status": c.status,
        "ours": _num(c.ours),
        "theirs": _num(c.theirs),
        "detail": c.detail,
    }


@router.get("/definitions")
def definitions() -> dict:
    """Explicación de métricas y factores (para la interfaz)."""
    return {
        "metrics": METRICS,
        "factors": {
            f: {"label": FACTOR_LABELS[f], "metrics": [m for m, _ in ms]}
            for f, ms in FACTORS.items()
        },
    }


def universe_insights(analyses: dict) -> tuple[dict[int, insights.Insights], dict[str, dict]]:
    """Conclusiones de cada empresa, comparándola con la mediana de su sector."""
    by_sector: dict[str | None, list] = {}
    for a in analyses.values():
        by_sector.setdefault(a.profile.sector if a.profile else None, []).append(a)
    medians = {sec: insights.sector_medians(group) for sec, group in by_sector.items()}
    out = {
        a.instrument.id: insights.analyze(a, medians[a.profile.sector if a.profile else None])
        for a in analyses.values()
    }
    return out, medians


def _insights_out(ins: insights.Insights) -> dict:
    fv = ins.fair
    return {
        "fair_value": {
            "price": _num(fv.price),
            "value": _num(fv.value),
            "low": _num(fv.low),
            "high": _num(fv.high),
            "upside": _num(fv.upside),
            "verdict": fv.verdict,
            "models": [
                {"key": m.key, "name": m.name, "value": _num(m.value), "explanation": m.explanation}
                for m in fv.models
            ],
        },
        "health": {"score": ins.health, "label": ins.health_label},
        "snowflake": ins.flake,
        "strengths": ins.strengths,
        "weaknesses": ins.weaknesses,
        "checks": [{"axis": c.axis, "label": c.label, "passed": c.passed} for c in ins.items],
        "moat": _moat_out(ins.moat),
        "stars": _stars_out(ins.stars),
    }


def _moat_out(m) -> dict | None:
    if m is None:
        return None
    return {"level": m.level, "trend": m.trend, "measure": m.measure, "median": _num(m.median),
            "years": m.years, "history": [{"year": y, "value": _num(v)} for y, v in m.history],
            "reasons": m.reasons}  # fmt: skip


def _stars_out(s) -> dict | None:
    if s is None:
        return None
    return {"stars": s.stars, "uncertainty": s.uncertainty, "margin": _num(s.margin),
            "reasons": s.reasons, "buy_below": _num(s.buy_below),
            "sell_above": _num(s.sell_above)}  # fmt: skip


def _insiders_out(session, instrument_id: int) -> list[dict]:
    """Operaciones de directivos del último año (las 20 más recientes)."""
    from datetime import timedelta

    from app.fundamentals.insiders import recent

    since = date.today() - timedelta(days=365)
    trades = recent(session, [instrument_id], since).get(instrument_id, [])
    return [
        {"date": t.date, "insider": t.insider, "position": t.position, "kind": t.kind,
         "shares": _num(t.shares), "value": _num(t.value), "text": t.text}
        for t in trades[:20]
    ]  # fmt: skip


def _estimates_out(session, instrument_id: int) -> list[dict]:
    """Lo que esperan los analistas para este ejercicio y el siguiente, y cómo ha cambiado."""
    rows = estimates.latest_estimates(session, [instrument_id]).get(instrument_id, {})
    out = []
    for period, label in (("0y", "Este ejercicio"), ("+1y", "El siguiente")):
        e = rows.get(period)
        if e is None:
            continue
        out.append({
            "period": period, "label": label, "date": e.date, "currency": e.currency,
            "analysts": e.analysts, "eps": _num(e.eps_avg), "eps_low": _num(e.eps_low),
            "eps_high": _num(e.eps_high), "eps_growth": _num(e.eps_growth),
            "revenue": _num(e.revenue_avg), "revenue_growth": _num(e.revenue_growth),
            "eps_30d": _num(e.eps_30d), "eps_90d": _num(e.eps_90d),
            "up_30d": e.up_30d, "down_30d": e.down_30d,
        })  # fmt: skip
    return out


def _thesis_out(a, sector_median: dict) -> dict:
    qs = thesis.questions(a, {k: v for k, v in sector_median.items() if v is not None})
    v = thesis.verdict(qs, a.metrics.get("return_12m"))
    return {
        "verdict": v.__dict__,
        "questions": [q.__dict__ for q in qs],
    }


PEER_METRICS = ["pe", "ev_to_ebitda", "roic", "net_margin", "revenue_growth",
                "dividend_yield", "net_debt_to_ebitda", "market_cap"]  # fmt: skip


@router.get("/screener")
def screener(session: SessionDep, universe: str = "es", refresh: bool = False) -> list[dict]:
    if refresh:  # recalcular aunque haya resultados recientes en memoria
        service.clear_cache()
    analyses = service.analyze_universe(session, universe)
    ins, medians = universe_insights(analyses)
    shown = analyses.values()
    if universe == custom.MINE:
        mine = set(
            session.scalars(
                select(UniverseMember.instrument_id).where(UniverseMember.universe == custom.MINE)
            )
        )
        shown = [a for a in shown if a.instrument.id in mine]
    rows = []
    for a in shown:
        sector = a.profile.sector if a.profile else None
        v = thesis.verdict(
            thesis.questions(a, medians.get(sector, {})), a.metrics.get("return_12m")
        )
        rows.append(_row(a, ins.get(a.instrument.id)) | {"thesis": v.label})
    return sorted(rows, key=lambda r: -(r["metrics"]["market_cap"] or 0))


@router.get("/companies/{instrument_id}")
def company(instrument_id: int, session: SessionDep, universe: str = "es") -> dict:
    if session.get(Instrument, instrument_id) is None:
        raise HTTPException(404, "Empresa no encontrada")
    analyses = service.analyze_universe(session, universe)
    a = analyses.get(instrument_id)
    if a is None:
        raise HTTPException(404, "Esta empresa no está en el universo de análisis")

    all_ins, _ = universe_insights(analyses)
    # Comparación con su sector: mediana de cada métrica entre las empresas del mismo sector.
    sector = a.profile.sector if a.profile else None
    peers = [x for x in analyses.values() if x.profile and x.profile.sector == sector]
    sector_median = {}
    for m in METRICS:
        values = [x.metrics.get(m) for x in peers if x.metrics.get(m) is not None]
        sector_median[m] = _num(statistics.median(values)) if len(values) >= 3 else None

    years = a.financials.years[:6]
    statements = [
        {"concept": c, "label": label, "values": [a.financials.get(c, y) for y in years]}
        for c, label in STATEMENT_ROWS
    ]
    p = a.profile
    return {
        **_row(a, all_ins[instrument_id]),
        "profile": {
            "industry": p.industry if p else None,
            "employees": p.employees if p else None,
            "website": p.website if p else None,
            "summary": p.summary if p else None,
            "financial_currency": p.financial_currency if p else None,
        },
        "metrics": {m: _num(v) for m, v in a.metrics.items()},
        "sector_median": sector_median,
        "sector_peers": len(peers),
        "insights": _insights_out(all_ins[instrument_id]),
        "thesis": _thesis_out(a, sector_median),
        "estimates": _estimates_out(session, instrument_id),
        "insiders": _insiders_out(session, instrument_id),
        "calendar": {
            "next_earnings": a.snapshot.next_earnings if a.snapshot else None,
            "ex_dividend_date": a.snapshot.ex_dividend_date if a.snapshot else None,
        },
        "peers": [
            {
                "id": x.instrument.id,
                "name": x.instrument.name,
                "ticker": x.instrument.ticker,
                "currency": x.instrument.currency or "EUR",
                "is_self": x.instrument.id == instrument_id,
                "metrics": {k: _num(x.metrics.get(k)) for k in PEER_METRICS},
                "fair_upside": _num(all_ins[x.instrument.id].fair.upside)
                if len(all_ins[x.instrument.id].fair.models) >= 2
                else None,
                "health": all_ins[x.instrument.id].health,
            }
            for x in [a, *insights.closest_peers(a, peers)]
        ],
        "factor_details": {
            f: {"score": _num(fs.score), "metrics": {m: _num(v) for m, v in fs.metrics.items()}}
            for f, fs in a.factors.items()
        },
        "piotroski_detail": _score(a.piotroski),
        "altman_detail": _score(a.altman),
        "beneish_detail": _score(a.beneish) if a.beneish else None,
        "internal_checks": [_check(c) for c in a.internal_checks],
        "provider_checks": [_check(c) for c in a.provider_checks],
        "source_checks": [_check(c) for c in a.source_checks],
        "source_year": a.source_year,
        "lei": a.instrument.lei,
        "checks_summary": reliability_summary(a.internal_checks + a.provider_checks),
        "valuation_years": [
            {k: (v.isoformat() if k == "year" else _num(v)) for k, v in r.items()}
            for r in a.valuation_years
        ],
        "valuation_vs_history": {
            m: {k: _num(v) for k, v in d.items()} for m, d in a.valuation_vs_history.items()
        },
        "data_quality": {**a.data_quality, "last_period": a.data_quality["last_period"]},
        "statement_years": [y.isoformat() for y in years],
        "statements": statements,
        "analyst_history": [
            {
                "date": s.date,
                "price": float(s.price) if s.price is not None else None,
                "target_mean": float(s.target_mean) if s.target_mean is not None else None,
                "target_low": float(s.target_low) if s.target_low is not None else None,
                "target_high": float(s.target_high) if s.target_high is not None else None,
                "analyst_count": s.analyst_count,
                "recommendation_mean": (
                    float(s.recommendation_mean) if s.recommendation_mean is not None else None
                ),
            }
            for s in service.snapshot_history(session, instrument_id)
        ],
        "as_of": date.today(),
    }


class AddCompanyIn(BaseModel):
    ticker: str = Field(min_length=1, max_length=20)


@router.get("/lookup")
def lookup(q: str) -> list[dict]:
    """Busca acciones de cualquier bolsa por nombre o ticker."""
    q = q.strip()
    if len(q) < 2:
        return []
    try:
        return custom.lookup(q)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"No se ha podido buscar: {e}") from e


@router.post("/companies")
def add_company(body: AddCompanyIn, session: SessionDep) -> dict:
    """Añade cualquier empresa: descarga sus cuentas y precios y la deja lista para analizar."""
    from app.fundamentals.yahoo import YahooFundamentals
    from app.market_data.yahoo import YahooProvider

    try:
        inst, code = custom.add_company(session, body.ticker, YahooFundamentals(), YahooProvider())
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    service.clear_cache()
    return {"id": inst.id, "name": inst.name, "ticker": inst.ticker, "universe": code}
