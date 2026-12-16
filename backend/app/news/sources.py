"""Fuente de noticias: el canal RSS de Google News (gratis, en castellano).

Solo se guardan el titular, el medio, la fecha y el enlace. No se descarga el artículo:
para leerlo entero hay que ir a la web del medio.
"""

import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

USER_AGENT = "Mozilla/5.0 (Aleph, app personal de análisis)"

# Nombre con el que se conoce a la empresa (la razón social casi nunca sale en las noticias).
ALIASES = {
    "ITX.MC": "Inditex",
    "NXT.MC": "Nextil",
    "SAN.MC": "Banco Santander",
    "BBVA.MC": "BBVA",
    "IBE.MC": "Iberdrola",
    "TEF.MC": "Telefónica",
    "AMS.MC": "Amadeus",
    "CABK.MC": "CaixaBank",
    "ELE.MC": "Endesa",
    "REP.MC": "Repsol",
    "IAG.MC": "IAG",
    "FER.MC": "Ferrovial",
    "AENA.MC": "Aena",
    "GRF.MC": "Grifols",
    "CLNX.MC": "Cellnex",
    "NTGY.MC": "Naturgy",
    "RED.MC": "Redeia",
    "MAP.MC": "Mapfre",
    "SAB.MC": "Banco Sabadell",
    "BKT.MC": "Bankinter",
    "MRL.MC": "Merlin Properties",
    "COL.MC": "Colonial",
    "MTS.MC": "ArcelorMittal",
    "ANA.MC": "Acciona",
    "ANE.MC": "Acciona Energía",
    "ACS.MC": "ACS",
    "CAF.MC": "CAF",
    "ENG.MC": "Enagás",
    "LOG.MC": "Logista",
    "IDR.MC": "Indra",
    "SCYR.MC": "Sacyr",
    "UNI.MC": "Unicaja",
    "ACX.MC": "Acerinox",
    "MEL.MC": "Meliá",
    "SLR.MC": "Solaria",
    "FDR.MC": "Fluidra",
    "ROVI.MC": "Rovi",
    "PUIG.MC": "Puig",
    "VIS.MC": "Viscofan",
    "EBRO.MC": "Ebro Foods",
    "CIE.MC": "CIE Automotive",
    "TRE.MC": "Técnicas Reunidas",
    "OHLA.MC": "OHLA",
    "PHM.MC": "Pharma Mar",
    "A3M.MC": "Atresmedia",
    "PRS.MC": "Prisa",
    "DIA.MC": "Dia supermercados",
    "EDR.MC": "eDreams",
    "GEST.MC": "Gestamp",
    "TLGO.MC": "Talgo",
    "CCEP.MC": "Coca-Cola Europacific",
    "AIR.MC": "Airbus",
}

# Búsquedas con contexto para nombres ambiguos (si no, salen noticias de homónimos).
QUERY_OVERRIDES = {
    "CAF.MC": '"CAF" (trenes OR ferrocarril OR tranvía OR metro OR Beasain)',
    "IAG.MC": '"IAG" (Iberia OR "British Airways" OR Vueling OR aerolínea)',
    "ACS.MC": '"ACS" (Florentino OR construcción OR Hochtief OR Turner OR concesiones)',
    "DIA.MC": '"Dia" (supermercados OR distribución OR tiendas)',
    "PRM.MC": '"Prim" (ortopedia OR sanitario OR "Prim S.A.")',
    "SOL.MC": '"Soltec"',
    "RED.MC": '"Redeia" OR "Red Eléctrica"',
    "LOG.MC": '"Logista"',
    "MAP.MC": '"Mapfre"',
}

LEGAL = re.compile(
    r",?\s*\b(S\.?\s?A\.?(U\.?)?|S\.?L\.?|SE|N\.?V\.?|PLC|Socimi|SOCIMI|S\.?M\.?E\.?)\b\.?", re.I
)


def search_name(ticker: str, name: str) -> str:
    """Nombre para buscar noticias: el alias conocido o la razón social sin "S.A." y similares."""
    if ticker in ALIASES:
        return ALIASES[ticker]
    clean = LEGAL.sub("", name).strip(" ,.")
    return re.sub(r"\s+", " ", clean)


@dataclass(frozen=True)
class RawNews:
    url: str
    title: str
    source_name: str | None
    published_at: datetime


def parse_rss(xml: bytes) -> list[RawNews]:
    items = []
    for it in ET.fromstring(xml).findall(".//item"):
        title = (it.findtext("title") or "").strip()
        source = it.findtext("source")
        # Google añade " - Medio" al final del titular: se quita, ya se guarda aparte.
        if source and title.endswith(f" - {source}"):
            title = title[: -len(source) - 3]
        try:
            published = parsedate_to_datetime(it.findtext("pubDate") or "")
        except (TypeError, ValueError):
            published = datetime.now(UTC)
        link = it.findtext("link") or ""
        if title and link:
            items.append(RawNews(link[:1000], title[:500], source, published))
    return items


def search_query(ticker: str, name: str) -> str:
    """Búsqueda para Google News: con contexto si el nombre es ambiguo, si no, el nombre exacto."""
    return QUERY_OVERRIDES.get(ticker) or f'"{search_name(ticker, name)}"'


RETRY_WAITS = (5, 20)  # segundos de espera antes de cada reintento


def google_news(query: str, days: int = 30) -> list[RawNews]:
    """`query` es una búsqueda de Google ya formada (p. ej. '"Amper"')."""
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": f"{query} when:{days}d", "hl": "es", "gl": "ES", "ceid": "ES:es"}
    )
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    # Google corta a veces por pedir demasiado seguido (error 429): se espera y se reintenta.
    for wait in (*RETRY_WAITS, None):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return parse_rss(r.read())
        except urllib.error.HTTPError as e:
            if e.code != 429 or wait is None:
                raise
            time.sleep(wait)
    return []
