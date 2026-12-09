"""API del Centro de análisis."""

import statistics
from datetime import date

from fastapi import APIRouter, HTTPException

from app.analysis import service
from app.analysis.definitions import METRICS, STATEMENT_ROWS
from app.analysis.factors import FACTOR_LABELS, FACTORS
from app.analysis.metrics import ScoreResult
from app.analysis.reliability import Check, reliability_summary
from app.api.deps import SessionDep
from app.models import Instrument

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


def _row(a: service.CompanyAnalysis) -> dict:
    p, s = a.profile, a.snapshot
    q = a.data_quality
    return {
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


@router.get("/screener")
def screener(session: SessionDep, universe: str = "es", refresh: bool = False) -> list[dict]:
    if refresh:  # recalcular aunque haya resultados recientes en memoria
        service.clear_cache()
    analyses = service.analyze_universe(session, universe)
    return sorted(
        (_row(a) for a in analyses.values()),
        key=lambda r: -(r["metrics"]["market_cap"] or 0),
    )


@router.get("/companies/{instrument_id}")
def company(instrument_id: int, session: SessionDep, universe: str = "es") -> dict:
    if session.get(Instrument, instrument_id) is None:
        raise HTTPException(404, "Empresa no encontrada")
    analyses = service.analyze_universe(session, universe)
    a = analyses.get(instrument_id)
    if a is None:
        raise HTTPException(404, "Esta empresa no está en el universo de análisis")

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
        **_row(a),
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
