"""Consultas de noticias ya analizadas."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import Instrument, NewsAnalysis, NewsItem
from app.news.llm import TOPICS


def _row(item: NewsItem, analysis: NewsAnalysis | None, inst: Instrument | None = None) -> dict:
    out = {
        "id": item.id,
        "title": item.title,
        "url": item.url,
        "source": item.source_name,
        "published_at": item.published_at,
        "analyzed": analysis is not None,
        "relevant": analysis.relevant if analysis else None,
        "sentiment": float(analysis.sentiment) if analysis else None,
        "topic": analysis.topic if analysis else None,
        "topic_label": TOPICS.get(analysis.topic) if analysis else None,
        "summary": analysis.summary if analysis else None,
    }
    if inst is not None:
        out |= {"instrument_id": inst.id, "ticker": inst.ticker, "company": inst.name}
    return out


def company_news(session: Session, instrument_id: int, days: int = 90) -> list[dict]:
    since = datetime.now(UTC) - timedelta(days=days)
    rows = session.execute(
        select(NewsItem, NewsAnalysis)
        .outerjoin(NewsAnalysis, NewsAnalysis.news_id == NewsItem.id)
        .where(NewsItem.instrument_id == instrument_id, NewsItem.published_at >= since)
        .order_by(NewsItem.published_at.desc())
    ).all()
    return [_row(i, a) for i, a in rows]


def latest(
    session: Session, days: int = 7, mood: str | None = None, limit: int = 150
) -> list[dict]:
    """Últimas noticias relevantes de todas las empresas (mood: 'pos', 'neg' o None)."""
    since = datetime.now(UTC) - timedelta(days=days)
    stmt = (
        select(NewsItem, NewsAnalysis, Instrument)
        .join(NewsAnalysis, NewsAnalysis.news_id == NewsItem.id)
        .join(Instrument, Instrument.id == NewsItem.instrument_id)
        .where(NewsItem.published_at >= since, NewsAnalysis.relevant)
        .order_by(NewsItem.published_at.desc())
        .limit(limit)
    )
    if mood == "pos":
        stmt = stmt.where(NewsAnalysis.sentiment >= 0.3)
    elif mood == "neg":
        stmt = stmt.where(NewsAnalysis.sentiment <= -0.3)
    return [_row(i, a, inst) for i, a, inst in session.execute(stmt).all()]


def summary(session: Session, days: int = 30) -> dict[int, dict]:
    """Por empresa: cuántas noticias relevantes y su tono medio en los últimos `days` días."""
    since = datetime.now(UTC) - timedelta(days=days)
    rows = session.execute(
        select(
            NewsItem.instrument_id,
            func.count(),
            func.avg(NewsAnalysis.sentiment),
            func.sum(case((NewsAnalysis.sentiment >= 0.3, 1), else_=0)),
            func.sum(case((NewsAnalysis.sentiment <= -0.3, 1), else_=0)),
        )
        .join(NewsAnalysis, NewsAnalysis.news_id == NewsItem.id)
        .where(NewsItem.published_at >= since, NewsAnalysis.relevant)
        .group_by(NewsItem.instrument_id)
    ).all()
    return {
        inst: {"count": n, "avg_sentiment": float(avg), "positive": int(pos), "negative": int(neg)}
        for inst, n, avg, pos, neg in rows
    }
