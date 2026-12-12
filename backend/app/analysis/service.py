"""Junta los datos de la base de datos con el motor de análisis."""

import time
from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analysis.banks import bank_metrics, is_bank
from app.analysis.estimates import estimate_metrics, latest_estimates
from app.analysis.factors import FACTORS, FactorScore, factor_scores
from app.analysis.financials import CONCEPTS, ESEF_CONCEPTS, Financials
from app.analysis.history import compare_with_history, valuation_by_year
from app.analysis.metrics import (
    MarketData,
    ScoreResult,
    altman_z,
    analyst_view,
    fundamental_metrics,
    piotroski,
    price_metrics,
)
from app.analysis.reliability import (
    Check,
    beneish,
    cross_source_checks,
    internal_checks,
    provider_checks,
    reliability_summary,
    with_official_retained_earnings,
)
from app.analysis.ttm import ttm_metrics
from app.fundamentals import insiders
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

KEY_SOURCE_CHECKS = {
    "Ventas",
    "Beneficio neto",
    "Activos totales",
    "Patrimonio",
    "Flujo de caja operativo",
}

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
    beneish: ScoreResult | None = None
    internal_checks: list[Check] = field(default_factory=list)
    provider_checks: list[Check] = field(default_factory=list)
    # Contraste con el informe anual oficial (segunda fuente, ESEF)
    source_checks: list[Check] = field(default_factory=list)
    source_year: date | None = None
    official: Financials | None = None
    valuation_years: list[dict] = field(default_factory=list)
    valuation_vs_history: dict[str, dict] = field(default_factory=dict)

    @property
    def alerts(self) -> list[str]:
        """Señales de alerta para revisar antes de fiarse de esta empresa (o de sus datos)."""
        out = []
        if self.altman.zone == "riesgo":
            out.append("Altman Z en zona de riesgo de quiebra")
        if self.beneish and self.beneish.zone == "posible manipulación":
            out.append("Beneish: señales de posible maquillaje contable")
        if self.piotroski.score is not None and self.piotroski.score <= 2:
            out.append("Piotroski muy bajo: la empresa empeora")
        fcf = [v for _, v in self.financials.series("free_cash_flow")[-3:]]
        if len(fcf) == 3 and all(v < 0 for v in fcf):
            out.append("Caja libre negativa los últimos 3 años")
        coverage = self.metrics.get("interest_coverage")
        if coverage is not None and coverage < 1.5:
            out.append("Apenas cubre los intereses de su deuda")
        broken = [
            c.name.split(" (")[0].lower()
            for c in self.internal_checks
            if c.status == "error" and c.name.startswith(("El balance", "Caja libre"))
        ]
        if broken:
            out.append(f"Las cuentas de la fuente no cuadran ({', '.join(broken)})")
        # Solo se avisa por las cifras en que una diferencia es grave. En caja, pasivos o
        # reservas las fuentes clasifican a veces de forma distinta (se ve en la ficha).
        source_errors = [
            c for c in self.source_checks if c.status == "error" and c.name in KEY_SOURCE_CHECKS
        ]
        if source_errors:
            names = ", ".join(c.name.lower() for c in source_errors)
            out.append(f"Yahoo y el informe oficial no coinciden en: {names}")
        if sum(c.status == "error" for c in self.provider_checks) >= 2:
            out.append("Nuestros cálculos y los del proveedor no coinciden")
        return out

    @property
    def data_quality(self) -> dict:
        """Cuánto podemos fiarnos del análisis de esta empresa, y por qué."""
        available = sum(self.metrics.get(m) is not None for m in KEY_METRICS)
        coverage = available / len(KEY_METRICS)
        years = len(self.financials.years)
        last = self.financials.years[0] if years else None
        stale = last is not None and (date.today() - last).days > 550
        notes = [self.currency_note] if self.currency_note else []
        checks = reliability_summary(
            self.internal_checks
            + self.provider_checks
            + [c for c in self.source_checks if c.name != "Beneficios retenidos"]
        )
        if self.source_checks:
            agree = sum(c.status == "ok" for c in self.source_checks)
            counted = sum(c.status != "sin_dato" for c in self.source_checks)
            notes.append(
                f"Contrastado con el informe oficial de {self.source_year.year}: "
                f"{agree} de {counted} cifras coinciden"
            )
        else:
            notes.append("Sin informe oficial para contrastar (solo una fuente)")
        if checks["errors"]:
            notes.append(
                f"{checks['errors']} comprobaciones de los datos fallan (ver «Contraste de datos»)"
            )
        if years < 3:
            notes.append(f"Solo {years} años de cuentas")
        if stale:
            notes.append(f"Últimas cuentas de {last.year}: pueden estar desactualizadas")
        if coverage < 0.6:
            notes.append(f"Faltan datos: solo {available} de {len(KEY_METRICS)} métricas")
        if self.analysts.get("coverage_reliability", "").startswith(("sin", "muy baja")):
            notes.append("Casi sin cobertura de analistas")
        score = 100 * coverage * min(years, 4) / 4 * (0.6 if stale else 1)
        score *= max(0.5, 1 - 0.15 * checks["errors"])  # cada comprobación fallida resta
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


def statement_currency(
    currency: str | None, f: Financials, snap: MarketSnapshot | None, rates: dict[str, float]
) -> str | None:
    """La moneda real de las cuentas anuales.

    A veces la fuente dice una moneda y las cuentas vienen en otra (Petrobras: dice reales,
    pero sus cuentas anuales están en dólares). Se detecta comparando las ventas de las
    cuentas con las ventas de los últimos 12 meses que da la propia fuente en su moneda:
    deberían parecerse. Si difieren mucho y otra moneda las cuadra, se usa esa.
    """
    revenue = f.latest("revenue")
    reported = float(snap.reported_revenue) if snap and snap.reported_revenue else None
    if not currency or currency not in rates or not revenue or not reported or revenue <= 0:
        return currency
    ratio = reported / revenue
    if 0.5 <= ratio <= 2:
        return currency
    for other in ("USD", "EUR"):
        if other != currency and other in rates:
            implied = rates[other] / rates[currency]  # cuántas unidades de la fuente por una
            if 0.6 <= ratio / implied <= 1.6:
                return other
    return currency


def _market_data(s: MarketSnapshot | None) -> MarketData:
    if s is None:
        return MarketData()
    f = lambda x: float(x) if x is not None else None  # noqa: E731
    return MarketData(
        price=f(s.price),
        market_cap=f(s.market_cap),
        dividend_rate=f(s.dividend_rate),
        trailing_dividend_rate=f(s.trailing_dividend_rate),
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


def _financials(
    session: Session,
    ids: list[int],
    source: str = "yahoo",
    concepts=CONCEPTS,
    period: PeriodType = PeriodType.ANNUAL,
) -> dict[int, Financials]:
    wanted = {name for names in concepts.values() for name in names}
    rows = session.execute(
        select(
            FinancialItem.instrument_id,
            FinancialItem.period_end,
            FinancialItem.item,
            FinancialItem.value,
        ).where(
            FinancialItem.instrument_id.in_(ids),
            FinancialItem.source == source,
            FinancialItem.period_type == period,
            FinancialItem.item.in_(wanted),
        )
    )
    data: dict[int, dict[date, dict[str, float]]] = defaultdict(lambda: defaultdict(dict))
    for inst, period_end, item, value in rows:
        data[inst][period_end][item] = float(value)
    return {i: Financials(dict(data[i]), concepts) for i in ids}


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
    official = _financials(session, ids, source="esef", concepts=ESEF_CONCEPTS)
    prices = _prices(session, ids, today - timedelta(days=5 * 366))
    rates = latest_rates(session)
    estimates = latest_estimates(session, ids)
    quarterly = _financials(session, ids, period=PeriodType.QUARTERLY)
    trades = insiders.recent(session, ids, today - timedelta(days=182))

    result = {}
    for inst in instruments:
        f, snap, prof = fins[inst.id], snapshots.get(inst.id), profiles.get(inst.id)
        m = _market_data(snap)
        sector = prof.sector if prof else None

        # Las cuentas pueden estar en otra moneda que la cotización (p. ej. reales brasileños y
        # precio en euros): hay que pasarlas a la moneda del precio, o los ratios salen absurdos.
        currency = prof.financial_currency if prof else None
        quote = (inst.currency or "EUR").upper()
        currency_note = None
        fixed = statement_currency(currency, f, snap, rates)
        if fixed != currency:
            currency_note = f"La fuente dice {currency}, pero las cuentas vienen en {fixed}"
            currency = fixed
        # Para los beneficios retenidos (Altman Z) se usa el informe oficial si lo hay: Yahoo
        # suele dejar fuera las reservas de las empresas españolas.
        f_best = with_official_retained_earnings(f, official[inst.id])
        f_eur = f_best
        if currency and currency != quote:
            if currency in rates and quote in rates:
                f_eur = f_best.converted(rates[currency] / rates[quote])
                currency_note = currency_note or (
                    f"Cuentas en {currency}, convertidas a {quote} al cambio actual"
                )
            else:
                m = replace(m, market_cap=None)  # sin cambio, no se calculan ratios de valoración
                currency_note = f"Cuentas en {currency} sin tipo de cambio: no hay valoración"
        elif currency is None:
            currency_note = "La fuente no indica la moneda de las cuentas (se asume euros)"

        inst_prices = prices.get(inst.id, [])
        metrics = fundamental_metrics(f_eur, m) | price_metrics(inst_prices, today)
        metrics |= estimate_metrics(estimates.get(inst.id), m.price, quote)
        # Últimos 12 meses, en la misma moneda que el resto de cifras.
        q = quarterly[inst.id]
        same = not currency or currency == quote
        rate = 1 if same else rates.get(currency, 1) / rates.get(quote, 1)
        metrics |= insiders.insider_metrics(trades.get(inst.id, []), m.market_cap)
        metrics |= ttm_metrics(q.converted(rate) if rate != 1 else q, m.market_cap, today)
        if is_bank(prof.industry if prof else None):
            metrics |= bank_metrics(f_eur, m.market_cap)
        pio, alt = piotroski(f_eur), altman_z(f_eur, m.market_cap, sector)
        metrics["piotroski"] = pio.score
        metrics["altman_z"] = alt.score
        years = valuation_by_year(f_eur, inst_prices)
        source_checks, source_year = cross_source_checks(f, official[inst.id])
        reported = {
            k: float(getattr(snap, k))
            if snap is not None and getattr(snap, k) is not None
            else None
            for k in REPORTED_FIELDS
        }
        result[inst.id] = CompanyAnalysis(
            inst,
            prof,
            snap,
            f,
            metrics,
            pio,
            alt,
            analyst_view(m),
            currency_note=currency_note,
            beneish=beneish(f_eur, sector),
            internal_checks=internal_checks(f_eur, m.market_cap, m.price),
            source_checks=source_checks,
            source_year=source_year,
            official=official[inst.id],
            provider_checks=provider_checks(f, metrics, reported),
            valuation_years=years,
            valuation_vs_history=compare_with_history(metrics, years),
        )
    return result


REPORTED_FIELDS = [
    "reported_revenue",
    "reported_ebitda",
    "reported_net_margin",
    "reported_operating_margin",
    "reported_roe",
    "reported_debt_to_equity",
    "reported_total_debt",
    "reported_total_cash",
    "reported_free_cashflow",
    "reported_revenue_growth",
]


# Caché en memoria: analizar todo el universo tarda ~1-2 s y los datos cambian una vez al día.
_cache: dict[str, tuple[float, dict[int, CompanyAnalysis]]] = {}
CACHE_SECONDS = 600


def clear_cache() -> None:
    _cache.clear()


def analyze_universe(session: Session, code: str) -> dict[int, CompanyAnalysis]:
    cached = _cache.get(code)
    if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
        return cached[1]
    # Las añadidas por ti se comparan con todas las demás (si no, no habría sector con el que
    # comparar): se analizan junto al resto y el buscador muestra solo las tuyas.
    codes = ["es", "eu", "us", "mine"] if code == "mine" else [code]
    instruments = list(
        session.scalars(
            select(Instrument)
            .join(UniverseMember)
            .where(UniverseMember.universe.in_(codes))
            .distinct()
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
