"""Junta los datos de la base de datos con el motor de análisis."""

import time
from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analysis.factors import FACTORS, FactorScore, factor_scores
from app.analysis.financials import CONCEPTS, Financials
from app.analysis.metrics import (
    MarketData,
    ScoreResult,
    altman_z,
    analyst_view,
    fundamental_metrics,
    piotroski,
    price_metrics,
)
from app.market_data.fx import latest_rates
from app.models import (
    CompanyProfile,
    FinancialItem,
    Instrument,
    MarketSnapshot,
    PeriodType,
    Price,
    UniverseMember,
)

# Métricas clave para medir cuántos datos tenemos de cada empresa.
KEY_METRICS = [m for metrics in FACTORS.values() for m, _ in metrics]


@dataclass
class CompanyAnalysis:
    instrument: Instrument
    profile: CompanyProfile | None
    snapshot: MarketSnapshot | None
    financials: Financials
    metrics: dict[str, float | None]
    piotroski: ScoreResult
    altman: ScoreResult
    analysts: dict
    factors: dict[str, FactorScore] = field(default_factory=dict)
    currency_note: str | None = None

    @property
    def data_quality(self) -> dict:
        """Cuánto podemos fiarnos del análisis de esta empresa, y por qué."""
        available = sum(self.metrics.get(m) is not None for m in KEY_METRICS)
        coverage = available / len(KEY_METRICS)
        years = len(self.financials.years)
        last = self.financials.years[0] if years else None
        stale = last is not None and (date.today() - last).days > 550
        notes = [self.currency_note] if self.currency_note else []
        if years < 3:
            notes.append(f"Solo {years} años de cuentas")
        if stale:
            notes.append(f"Últimas cuentas de {last.year}: pueden estar desactualizadas")
        if coverage < 0.6:
            notes.append(f"Faltan datos: solo {available} de {len(KEY_METRICS)} métricas")
        if self.analysts.get("coverage_reliability", "").startswith(("sin", "muy baja")):
            notes.append("Casi sin cobertura de analistas")
        score = 100 * coverage * min(years, 4) / 4 * (0.6 if stale else 1)
        level = "alta" if score >= 75 else "media" if score >= 45 else "baja"
        return {
            "score": round(score),
            "level": level,
            "notes": notes,
            "metrics_available": available,
            "metrics_total": len(KEY_METRICS),
            "years": years,
            "last_period": last,
        }


def _market_data(s: MarketSnapshot | None) -> MarketData:
    if s is None:
        return MarketData()
    f = lambda x: float(x) if x is not None else None  # noqa: E731
    return MarketData(
        price=f(s.price),
        market_cap=f(s.market_cap),
        dividend_rate=f(s.dividend_rate),
        analyst_count=s.analyst_count,
        target_mean=f(s.target_mean),
        target_high=f(s.target_high),
        target_low=f(s.target_low),
        recommendation_mean=f(s.recommendation_mean),
        strong_buy=s.strong_buy,
        buy=s.buy,
        hold=s.hold,
        sell=s.sell,
        strong_sell=s.strong_sell,
    )


def _latest_snapshots(session: Session, ids: list[int]) -> dict[int, MarketSnapshot]:
    latest = (
        select(MarketSnapshot.instrument_id, func.max(MarketSnapshot.date).label("d"))
        .where(MarketSnapshot.instrument_id.in_(ids))
        .group_by(MarketSnapshot.instrument_id)
        .subquery()
    )
    rows = session.scalars(
        select(MarketSnapshot).join(
            latest,
            (MarketSnapshot.instrument_id == latest.c.instrument_id)
            & (MarketSnapshot.date == latest.c.d),
        )
    )
    return {s.instrument_id: s for s in rows}


def _financials(session: Session, ids: list[int]) -> dict[int, Financials]:
    wanted = {name for names in CONCEPTS.values() for name in names}
    rows = session.execute(
        select(
            FinancialItem.instrument_id,
            FinancialItem.period_end,
            FinancialItem.item,
            FinancialItem.value,
        ).where(
            FinancialItem.instrument_id.in_(ids),
            FinancialItem.period_type == PeriodType.ANNUAL,
            FinancialItem.item.in_(wanted),
        )
    )
    data: dict[int, dict[date, dict[str, float]]] = defaultdict(lambda: defaultdict(dict))
    for inst, period_end, item, value in rows:
        data[inst][period_end][item] = float(value)
    return {i: Financials(dict(data[i])) for i in ids}


def _prices(session: Session, ids: list[int], since: date) -> dict[int, list[tuple[date, float]]]:
    rows = session.execute(
        select(Price.instrument_id, Price.date, Price.close)
        .where(Price.instrument_id.in_(ids), Price.date >= since)
        .order_by(Price.instrument_id, Price.date)
    )
    out: dict[int, list[tuple[date, float]]] = defaultdict(list)
    for inst, d, close in rows:
        out[inst].append((d, float(close)))
    return out


def analyze(session: Session, instruments: list[Instrument]) -> dict[int, CompanyAnalysis]:
    today = date.today()
    ids = [i.id for i in instruments]
    profiles = {
        p.instrument_id: p
        for p in session.scalars(
            select(CompanyProfile).where(CompanyProfile.instrument_id.in_(ids))
        )
    }
    snapshots = _latest_snapshots(session, ids)
    fins = _financials(session, ids)
    prices = _prices(session, ids, today - timedelta(days=5 * 366))
    rates = latest_rates(session)

    result = {}
    for inst in instruments:
        f, snap, prof = fins[inst.id], snapshots.get(inst.id), profiles.get(inst.id)
        m = _market_data(snap)
        sector = prof.sector if prof else None

        # Las cuentas pueden estar en otra moneda (p. ej. reales brasileños) y el precio en
        # euros: hay que convertirlas antes de mezclarlas, o los ratios salen absurdos.
        currency = prof.financial_currency if prof else None
        currency_note = None
        f_eur = f
        if currency and currency != "EUR":
            if currency in rates:
                f_eur = f.converted(rates[currency])
                currency_note = f"Cuentas en {currency}, convertidas a euros al cambio actual"
            else:
                m = replace(m, market_cap=None)  # sin cambio, no se calculan ratios de valoración
                currency_note = f"Cuentas en {currency} sin tipo de cambio: no hay valoración"
        elif currency is None:
            currency_note = "La fuente no indica la moneda de las cuentas (se asume euros)"

        metrics = fundamental_metrics(f_eur, m) | price_metrics(prices.get(inst.id, []), today)
        pio, alt = piotroski(f_eur), altman_z(f_eur, m.market_cap, sector)
        metrics["piotroski"] = pio.score
        metrics["altman_z"] = alt.score
        result[inst.id] = CompanyAnalysis(
            inst, prof, snap, f, metrics, pio, alt, analyst_view(m), currency_note=currency_note
        )
    return result


# Caché en memoria: analizar todo el universo tarda ~1-2 s y los datos cambian una vez al día.
_cache: dict[str, tuple[float, dict[int, CompanyAnalysis]]] = {}
CACHE_SECONDS = 600


def clear_cache() -> None:
    _cache.clear()


def analyze_universe(session: Session, code: str) -> dict[int, CompanyAnalysis]:
    cached = _cache.get(code)
    if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
        return cached[1]
    instruments = list(
        session.scalars(
            select(Instrument).join(UniverseMember).where(UniverseMember.universe == code)
        )
    )
    analyses = analyze(session, instruments)
    scores = factor_scores({k: a.metrics for k, a in analyses.items()})
    for k, a in analyses.items():
        a.factors = scores[k]
    _cache[code] = (time.monotonic(), analyses)
    return analyses


def universes_of(session: Session, instrument_id: int) -> list[str]:
    return list(
        session.scalars(
            select(UniverseMember.universe).where(UniverseMember.instrument_id == instrument_id)
        )
    )


def snapshot_history(session: Session, instrument_id: int) -> list[MarketSnapshot]:
    return list(
        session.scalars(
            select(MarketSnapshot)
            .where(MarketSnapshot.instrument_id == instrument_id)
            .order_by(MarketSnapshot.date)
        )
    )
