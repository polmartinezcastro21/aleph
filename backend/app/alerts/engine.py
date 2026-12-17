"""Reúne los datos, aplica las reglas y guarda las alertas nuevas."""

from collections import defaultdict
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.alerts import rules
from app.models import (
    Alert,
    Instrument,
    InstrumentType,
    MarketSnapshot,
    NewsAnalysis,
    NewsItem,
    Portfolio,
    Price,
    PriceIngestion,
    Transaction,
    User,
    WatchlistItem,
)


def watched_ids(session: Session, user: User) -> set[int]:
    """Lo que sigue el usuario y lo que tiene (o ha tenido) en sus carteras."""
    followed = set(
        session.scalars(select(WatchlistItem.instrument_id).where(WatchlistItem.user_id == user.id))
    )
    owned = set(
        session.scalars(
            select(Transaction.instrument_id)
            .join(Portfolio)
            .where(Portfolio.user_id == user.id)
            .distinct()
        )
    )
    return followed | owned


def _prices(session: Session, ids: set[int], since: date) -> dict[int, list[tuple[date, float]]]:
    out: dict[int, list[tuple[date, float]]] = defaultdict(list)
    for inst, d, p in session.execute(
        select(Price.instrument_id, Price.date, func.coalesce(Price.adj_close, Price.close))
        .where(Price.instrument_id.in_(ids), Price.date >= since)
        .order_by(Price.instrument_id, Price.date)
    ):
        out[inst].append((d, float(p)))
    return out


def collect(session: Session, user: User, today: date | None = None) -> list[rules.Draft]:
    today = today or date.today()
    ids = watched_ids(session, user)
    drafts: list[rules.Draft] = []
    if ids:
        instruments = {
            i.id: i for i in session.scalars(select(Instrument).where(Instrument.id.in_(ids)))
        }
        prices = _prices(session, ids, today - timedelta(days=400))
        for iid, inst in instruments.items():
            p = prices.get(iid, [])
            # Solo precios recientes: no avisar de una caída de hace semanas.
            if p and (today - p[-1][0]).days <= 5:
                drafts += rules.daily_drop(iid, inst.name, inst.type, p)
                drafts += rules.drawdown_from_high(iid, inst.name, p)

        snaps: dict[int, list[rules.AnalystSnap]] = defaultdict(list)
        for s in session.scalars(
            select(MarketSnapshot).where(
                MarketSnapshot.instrument_id.in_(ids),
                MarketSnapshot.date >= today - timedelta(days=60),
            )
        ):
            snaps[s.instrument_id].append(
                rules.AnalystSnap(
                    s.date,
                    float(s.target_mean) if s.target_mean is not None else None,
                    s.analyst_count,
                    float(s.recommendation_mean) if s.recommendation_mean is not None else None,
                )
            )
        for iid, sn in snaps.items():
            drafts += rules.analyst_change(iid, instruments[iid].name, sn)

        stocks = [i for i in instruments.values() if i.type == InstrumentType.STOCK]
        if stocks:
            from app.analysis import thesis
            from app.analysis.service import analyze_universe  # evita importación circular
            from app.api.analysis import universe_insights

            for code in ("es", "eu", "us", "mine"):
                analyses = analyze_universe(session, code)
                _, medians = universe_insights(analyses)
                for inst in stocks:
                    a = analyses.get(inst.id)
                    if a is None:
                        continue
                    if code == "es":
                        drafts += rules.risk_signals(inst.id, inst.name, a.alerts)
                    sector = a.profile.sector if a.profile else None
                    qs = thesis.questions(a, medians.get(sector, {}))
                    v = thesis.verdict(qs, a.metrics.get("return_12m"))
                    failed = [q.question.strip("¿?") for q in qs if q.status == thesis.BAD]
                    drafts += rules.thesis_danger(inst.id, inst.name, v.label, failed, today.year)
                    revision = a.metrics.get("eps_revision_30d")
                    month = today.strftime("%Y-%m")
                    drafts += rules.estimate_revision(inst.id, inst.name, revision, month)

        from app.fundamentals.insiders import recent

        for iid, trades in recent(session, list(ids), today - timedelta(days=14)).items():
            if iid in instruments:
                drafts += rules.insider_buy(iid, instruments[iid].name, trades, today)

        news: dict[int, list[rules.NewsLite]] = defaultdict(list)
        for item, an in session.execute(
            select(NewsItem, NewsAnalysis)
            .join(NewsAnalysis, NewsAnalysis.news_id == NewsItem.id)
            .where(
                NewsItem.instrument_id.in_(ids),
                NewsAnalysis.relevant,
                NewsItem.published_at >= datetime.now(UTC) - timedelta(days=4),
            )
        ):
            news[item.instrument_id].append(
                rules.NewsLite(
                    item.id,
                    item.title,
                    item.source_name,
                    item.published_at.date(),
                    float(an.sentiment),
                )
            )
        for iid, n in news.items():
            drafts += rules.negative_news(iid, instruments[iid].name, n, today)

    from app import screens

    for screen, companies in screens.entries(session, user):
        drafts += rules.screen_entry(screen.id, screen.name, companies, today)

    drafts += coach(session, user, today)

    from app.models import AnalystEstimate, StrategyRebalance

    first_estimate = session.scalar(select(func.min(AnalystEstimate.date)))
    months = session.scalar(select(func.count(func.distinct(StrategyRebalance.date))))
    drafts += rules.lab_ready((today - first_estimate).days if first_estimate else 0, months or 0)

    since = datetime.now(UTC) - timedelta(hours=24)
    total, errors = session.execute(
        select(func.count(), func.count().filter(PriceIngestion.status == "error")).where(
            PriceIngestion.finished_at >= since
        )
    ).one()
    drafts += rules.update_errors(errors, total, today)
    return drafts


def coach(session: Session, user: User, today: date) -> list[rules.Draft]:
    """Entrenador del inversor en fondos: rebalanceo, aportación del mes y calma en las caídas."""
    from app.api.planning import _plan_state
    from app.models import MacroObservation, PortfolioKind, TargetAllocation

    drafts: list[rules.Draft] = []
    with_targets = set(session.scalars(select(TargetAllocation.portfolio_id).distinct()))
    for p in session.scalars(
        select(Portfolio).where(Portfolio.user_id == user.id, Portfolio.kind == PortfolioKind.REAL)
    ):
        if p.id not in with_targets:
            continue
        state = _plan_state(session, p)
        if abs(state["target_sum"] - 1) > 0.001:
            continue
        drafts += rules.monthly_contribution(p.id, p.name, today)
        if state["total"] > 0 and state["rows"]:
            worst = max(state["rows"], key=lambda r: abs(r["drift"]))
            drafts += rules.rebalance_drift(p.id, p.name, abs(worst["drift"]), worst["name"], today)
    # La bolsa mundial (MSCI World) frente a su máximo del último año.
    points = session.execute(
        select(MacroObservation.date, MacroObservation.value)
        .where(
            MacroObservation.series == "msci_world",
            MacroObservation.date >= today - timedelta(days=365),
        )
        .order_by(MacroObservation.date)
    ).all()
    if points:
        peak_date, peak = max(points, key=lambda x: x[1])
        drafts += rules.market_drop(float(points[-1][1]) / float(peak) - 1, peak_date)
    return drafts


def generate(session: Session, user: User, today: date | None = None) -> int:
    """Guarda las alertas nuevas (las repetidas se ignoran). Devuelve cuántas son nuevas."""
    drafts = collect(session, user, today)
    if not drafts:
        return 0
    stmt = (
        insert(Alert)
        .values(
            [
                {
                    "user_id": user.id,
                    "instrument_id": d.instrument_id,
                    "kind": d.kind,
                    "severity": d.severity,
                    "title": d.title[:300],
                    "detail": d.detail,
                    "dedupe_key": d.key[:200],
                }
                for d in drafts
            ]
        )
        .on_conflict_do_nothing(constraint="alert_once")
        .returning(Alert.id)
    )
    new = session.execute(stmt).scalars().all()
    session.commit()
    if new and user.notify_topic:
        from app import notify

        alerts = session.scalars(select(Alert).where(Alert.id.in_(new))).all()
        try:
            notify.push_alerts(user.notify_topic, user.notify_min_severity, list(alerts))
        except Exception as e:  # noqa: BLE001 - sin internet, las alertas siguen en la app
            print(f"No se han podido enviar los avisos al móvil: {e}")
    return len(new)
