"""Recoger titulares y analizarlos con la IA local."""

import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Instrument, NewsAnalysis, NewsItem, UniverseMember
from app.news.llm import OllamaClient
from app.news.sources import RawNews, google_news, search_name, search_query

MAX_PER_COMPANY = 15  # titulares más recientes que se guardan cada vez
BATCH = 8  # titulares por consulta a la IA


def fetch_news(
    session: Session,
    instrument: Instrument,
    days: int = 30,
    source: Callable[[str, int], list[RawNews]] = google_news,
) -> int:
    """Guarda los titulares nuevos de una empresa. Devuelve cuántos eran nuevos."""
    raw = sorted(
        source(search_query(instrument.ticker, instrument.name), days),
        key=lambda r: r.published_at,
        reverse=True,
    )[:MAX_PER_COMPANY]
    if not raw:
        return 0
    stmt = (
        insert(NewsItem)
        .values(
            [
                {
                    "instrument_id": instrument.id,
                    "url": r.url,
                    "title": r.title,
                    "source_name": r.source_name,
                    "published_at": r.published_at,
                }
                for r in raw
            ]
        )
        .on_conflict_do_nothing(index_elements=[NewsItem.url])  # si ya la teníamos, se ignora
        .returning(NewsItem.id)  # devuelve solo las filas insertadas de verdad
    )
    inserted = session.execute(stmt).scalars().all()
    session.commit()
    return len(inserted)


def analyze_pending(
    session: Session, client: OllamaClient, limit: int | None = None, progress=print
) -> int:
    """Analiza con la IA los titulares que aún no tienen análisis, agrupados por empresa."""
    pending = session.execute(
        select(NewsItem, Instrument)
        .join(Instrument, Instrument.id == NewsItem.instrument_id)
        .outerjoin(NewsAnalysis, NewsAnalysis.news_id == NewsItem.id)
        .where(NewsAnalysis.news_id.is_(None))
        .order_by(NewsItem.instrument_id, NewsItem.published_at.desc())
        .limit(limit)
    ).all()
    by_company: dict[int, list[tuple[NewsItem, Instrument]]] = {}
    for item, inst in pending:
        by_company.setdefault(inst.id, []).append((item, inst))

    done = 0
    for rows in by_company.values():
        inst = rows[0][1]
        # Nombre corto + razón social: así la IA distingue homónimos (CAF la de trenes frente a
        # CAF el banco latinoamericano, IAG aerolíneas frente a IAG aseguradora...).
        short = search_name(inst.ticker, inst.name)
        name = short if short.lower() == inst.name.lower() else f"{short} ({inst.name})"
        for start in range(0, len(rows), BATCH):
            chunk = [item for item, _ in rows[start : start + BATCH]]
            results = client.analyze_headlines(
                name, [i.title for i in chunk], [i.source_name for i in chunk]
            )
            for a in results:
                session.add(
                    NewsAnalysis(
                        news_id=chunk[a.index].id,
                        model=client.model,
                        relevant=a.relevant,
                        sentiment=round(a.sentiment, 2),
                        topic=a.topic,
                        summary=a.summary,
                    )
                )
            session.commit()
            done += len(results)
        progress(f"{inst.ticker:<10} {len(rows):>3} titulares analizados")
    return done


def update_news(
    session: Session, code: str, client: OllamaClient | None, pause: float = 1.5, progress=print
) -> None:
    instruments = session.scalars(
        select(Instrument)
        .join(UniverseMember)
        .where(UniverseMember.universe == code)
        .order_by(Instrument.name)
    ).all()
    new = 0
    for n, inst in enumerate(instruments, 1):
        try:
            added = fetch_news(session, inst)
        except Exception as e:  # noqa: BLE001 - una empresa que falle no para el resto
            session.rollback()
            progress(f"[{n}/{len(instruments)}] error {inst.ticker}: {e}")
            continue
        new += added
        time.sleep(pause)  # no saturar a Google News
    progress(f"Titulares nuevos: {new}")
    if client is None or not client.available():
        progress("La IA local no está disponible: los titulares se analizarán más tarde")
        return
    analyze_pending(session, client, progress=progress)


def purge_old(session: Session, days: int = 365) -> int:
    """Borra titulares de hace más de un año (no hacen falta y ocupan espacio)."""
    cutoff = datetime.now(UTC) - timedelta(days=days)
    old = session.scalars(select(NewsItem).where(NewsItem.published_at < cutoff)).all()
    for item in old:
        session.delete(item)
    session.commit()
    return len(old)
