"""Aleph al día mientras está abierta: noticias cada hora y datos frescos de quien sale en ellas.

Cada vuelta (por defecto, cada 60 minutos):
1. Busca noticias nuevas de lo que tienes o sigues, y de un grupo rotatorio del resto de
   empresas (en unas horas se recorre toda la base de datos).
2. Si una empresa tiene noticias nuevas, se actualizan al momento su precio y sus cuentas.
3. La IA local analiza los titulares nuevos y se generan las alertas.

Va en segundo plano (un hilo aparte): la app sigue respondiendo mientras tanto. La
actualización completa de cada tarde (scripts/actualizar-diario.ps1) sigue haciéndose igual.
"""

import logging
import threading
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import select

from app.config import settings

log = logging.getLogger("aleph.live")

ROTATION = 30  # empresas del resto de la base que se revisan en cada vuelta
UNIVERSES = ("es", "eu", "us", "mine")


@dataclass
class LiveStatus:
    running: bool = False
    last_run: datetime | None = None
    next_run: datetime | None = None
    checked: int = 0
    new_news: int = 0
    refreshed: list[str] = field(default_factory=list)
    error: str | None = None


status = LiveStatus()
_cursor = 0  # por dónde va la rotación del resto de empresas


def run_once(
    session, news_source=None, prices=None, fundamentals=None, llm=None, filings=None
) -> LiveStatus:
    """Una vuelta completa. Las fuentes se pueden sustituir (para los tests)."""
    global _cursor
    from app.alerts.engine import generate as generate_alerts
    from app.alerts.engine import watched_ids
    from app.analysis.service import clear_cache
    from app.api.deps import users_for_tasks
    from app.fundamentals.ingestion import update_fundamentals
    from app.models import Instrument, UniverseMember
    from app.news.ingestion import analyze_pending, fetch_news

    users = users_for_tasks(session)
    mine = set().union(*(watched_ids(session, u) for u in users)) if users else set()
    everyone = list(
        session.scalars(
            select(Instrument.id)
            .join(UniverseMember)
            .where(UniverseMember.universe.in_(UNIVERSES))
            .distinct()
            .order_by(Instrument.id)
        )
    )
    rest = [i for i in everyone if i not in mine]
    if rest:
        start = _cursor % len(rest)
        batch = (rest + rest)[start : start + min(ROTATION, len(rest))]
        _cursor = start + len(batch)
    else:
        batch = []

    result = LiveStatus(last_run=datetime.now(UTC))
    for iid in [*sorted(mine), *batch]:
        inst = session.get(Instrument, iid)
        if inst is None or inst.type.value != "stock":
            continue
        result.checked += 1
        try:
            extra = {"source": news_source} if news_source else {}
            added = fetch_news(session, inst, days=7, **extra)
        except Exception as e:  # noqa: BLE001 - una empresa que falle no para el resto
            session.rollback()
            log.warning("noticias de %s: %s", inst.ticker, e)
            continue
        if added:
            result.new_news += added
            # Hay noticias nuevas: sus datos se ponen al día ya, sin esperar a la tarde.
            try:
                if prices is not None:
                    from app.market_data.ingestion import update_prices

                    update_prices(session, prices, inst)
                if fundamentals is not None:
                    update_fundamentals(session, fundamentals, inst)
                session.commit()
                result.refreshed.append(inst.ticker)
            except Exception as e:  # noqa: BLE001
                session.rollback()
                log.warning("datos de %s: %s", inst.ticker, e)
        time.sleep(0 if news_source else 1.0)  # no saturar a Google News

    # Comunicaciones oficiales a la CNMV (el canal solo tiene las del día).
    if filings is not None:
        from app.news.cnmv import store

        try:
            result.new_news += store(session, filings())
        except Exception as e:  # noqa: BLE001 - si la CNMV no responde, se sigue
            session.rollback()
            log.warning("CNMV: %s", e)

    if result.new_news:
        if llm is not None and llm.available():
            analyze_pending(session, llm, progress=lambda _m: None)
        clear_cache()
        from app import rankings

        rankings._cache = None
        for u in users:
            generate_alerts(session, u)
    return result


def _loop(minutes: int) -> None:
    from app.db import SessionLocal
    from app.fundamentals.yahoo import YahooFundamentals
    from app.market_data.yahoo import YahooProvider
    from app.news import cnmv
    from app.news.llm import OllamaClient

    global status
    time.sleep(120)  # deja arrancar la app tranquila antes de la primera vuelta
    while True:
        status.running = True
        try:
            with SessionLocal() as session:
                r = run_once(session, prices=YahooProvider(), fundamentals=YahooFundamentals(),
                             llm=OllamaClient(), filings=cnmv.fetch)  # fmt: skip
            status = r
        except Exception as e:  # noqa: BLE001 - el bucle no debe morir nunca
            log.exception("vuelta fallida")
            status.error = str(e)[:300]
        status.running = False
        status.next_run = datetime.fromtimestamp(time.time() + minutes * 60, UTC)
        time.sleep(minutes * 60)


def start() -> None:
    """Arranca el bucle si está activado (no en la demo ni en los tests)."""
    minutes = settings.live_update_minutes
    if minutes <= 0 or settings.demo_mode:
        return
    status.next_run = datetime.fromtimestamp(time.time() + 120, UTC)
    threading.Thread(target=_loop, args=(minutes,), name="aleph-live", daemon=True).start()
