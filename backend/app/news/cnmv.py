# ruff: noqa: E501 - direcciones largas de la CNMV
"""Comunicaciones oficiales de las empresas españolas a la CNMV.

- «Información privilegiada» (lo que puede mover la cotización: resultados, compras, ventas,
  ampliaciones de capital, cambios de previsiones…).
- «Otra información relevante» (juntas, dividendos, presentaciones, cambios en el consejo…).

La CNMV las publica gratis en un canal RSS, pero solo con las del día: por eso se revisa cada
hora mientras Aleph está abierta (app/live.py) y cada tarde. Cada comunicación se guarda como
una noticia de su empresa: así la IA local la analiza, sale en su ficha y genera alertas.

El formato del canal es algo irregular (etiquetas con mayúsculas, CDATA): se lee sin distinguir
mayúsculas de minúsculas.
"""

import re
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Instrument, NewsItem, UniverseMember
from app.news.sources import search_name

FEEDS = {
    "CNMV · Información privilegiada": "https://www.cnmv.es/portal/informacion-privilegiada/RSS.asmx/GetNoticiasCNMV",
    "CNMV · Otra información relevante": "https://www.cnmv.es/portal/Otra-Informacion-Relevante/RSS.asmx/GetNoticiasCNMV",
}


@dataclass(frozen=True)
class Filing:
    source: str
    title: str
    link: str
    guid: str
    published_at: datetime


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _child(el: ET.Element, name: str) -> str:
    for c in el:
        if _local(c.tag) == name:
            return (c.text or "").strip()
    return ""


def parse_feed(xml: bytes, source: str) -> list[Filing]:
    out = []
    for item in ET.fromstring(xml).iter():
        if _local(item.tag) != "item":
            continue
        title = _child(item, "title")
        desc = re.sub(r"<[^>]+>", " ", _child(item, "description")).strip()
        if desc and desc.lower() not in title.lower():
            title = f"{title} — {desc}" if title else desc
        link = _child(item, "link")
        guid = _child(item, "guid") or link
        try:
            published = parsedate_to_datetime(_child(item, "pubdate"))
        except (TypeError, ValueError):
            published = datetime.now(UTC)
        if title and (link or guid):
            out.append(Filing(source, " ".join(title.split())[:500], link, guid, published))
    return out


def fetch(timeout: int = 20) -> list[Filing]:
    filings = []
    for source, url in FEEDS.items():
        req = urllib.request.Request(url, headers={"User-Agent": "Aleph (app personal)"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            filings += parse_feed(r.read(), source)
    return filings


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def match(title: str, names: dict[int, str]) -> int | None:
    """La empresa de la que habla la comunicación: la de nombre más largo que aparezca."""
    text = f" {_norm(title)} "
    hits = [(len(n), iid) for iid, n in names.items() if n and f" {n} " in text]
    return max(hits)[1] if hits else None


def spanish_companies(session: Session) -> dict[int, str]:
    rows = session.execute(
        select(Instrument.id, Instrument.ticker, Instrument.name)
        .join(UniverseMember)
        .where(UniverseMember.universe == "es")
    ).all()
    # Nombres de 4 letras o más: con menos habría coincidencias falsas.
    return {
        iid: n for iid, t, name in rows if len(n := _norm(search_name(t, name))) >= 4
    }


def store(session: Session, filings: list[Filing]) -> int:
    """Guarda como noticias las comunicaciones que se pueden asignar a una empresa."""
    names = spanish_companies(session)
    rows = []
    for f in filings:
        iid = match(f.title, names)
        if iid is None:
            continue
        # El enlace de la CNMV a veces es genérico: el identificador lo hace único.
        url = f"{f.link or 'https://www.cnmv.es'}#{f.guid}"[:1000]
        rows.append({"instrument_id": iid, "url": url, "title": f.title,
                     "source_name": f.source, "published_at": f.published_at})  # fmt: skip
    if not rows:
        return 0
    stmt = insert(NewsItem).values(rows).on_conflict_do_nothing(index_elements=[NewsItem.url])
    inserted = session.execute(stmt.returning(NewsItem.id)).scalars().all()
    session.commit()
    return len(inserted)
