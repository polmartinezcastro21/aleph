"""Segunda fuente: informes anuales oficiales en formato ESEF (filings.xbrl.org).

Desde 2021, las empresas cotizadas de la UE presentan su informe anual en un formato digital
(ESEF) donde cada cifra va etiquetada con un concepto de las normas contables IFRS. La web
filings.xbrl.org, de XBRL International, los recopila y los ofrece gratis convertidos a JSON.
Es una fuente independiente de Yahoo: los números salen del propio informe de la empresa.
"""

import gzip
import json
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from difflib import SequenceMatcher
from time import sleep

from app.fundamentals.provider import StatementItem
from app.models import PeriodType, Statement

BASE_URL = "https://filings.xbrl.org"
MAX_RETRIES = 3
USER_AGENT = "Cartera/0.4 (app personal de analisis de inversiones)"

# Concepto IFRS -> estado financiero. Solo se guardan estos (el informe tiene cientos).
IFRS_CONCEPTS: dict[str, Statement] = {
    "ifrs-full:Revenue": Statement.INCOME,
    "ifrs-full:RevenueFromContractsWithCustomers": Statement.INCOME,
    "ifrs-full:GrossProfit": Statement.INCOME,
    "ifrs-full:ProfitLossFromOperatingActivities": Statement.INCOME,
    "ifrs-full:ProfitLossBeforeTax": Statement.INCOME,
    "ifrs-full:ProfitLoss": Statement.INCOME,
    "ifrs-full:ProfitLossAttributableToOwnersOfParent": Statement.INCOME,
    "ifrs-full:FinanceCosts": Statement.INCOME,
    "ifrs-full:DepreciationAndAmortisationExpense": Statement.INCOME,
    "ifrs-full:Assets": Statement.BALANCE,
    "ifrs-full:CurrentAssets": Statement.BALANCE,
    "ifrs-full:Liabilities": Statement.BALANCE,
    "ifrs-full:CurrentLiabilities": Statement.BALANCE,
    "ifrs-full:Equity": Statement.BALANCE,
    "ifrs-full:EquityAttributableToOwnersOfParent": Statement.BALANCE,
    "ifrs-full:RetainedEarnings": Statement.BALANCE,
    "ifrs-full:CashAndCashEquivalents": Statement.BALANCE,
    "ifrs-full:PropertyPlantAndEquipment": Statement.BALANCE,
    "ifrs-full:TradeAndOtherCurrentReceivables": Statement.BALANCE,
    "ifrs-full:CashFlowsFromUsedInOperatingActivities": Statement.CASHFLOW,
    "ifrs-full:PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities": Statement.CASHFLOW,  # noqa: E501
    "ifrs-full:DividendsPaidClassifiedAsFinancingActivities": Statement.CASHFLOW,
}


def _get_json(path_or_url: str) -> dict:
    url = path_or_url if path_or_url.startswith("http") else BASE_URL + path_or_url
    # Algunos archivos tienen espacios o acentos en el nombre: hay que codificarlos en la URL.
    url = urllib.parse.quote(url, safe=":/?&=%[]")
    req = urllib.request.Request(url, headers={"Accept-Encoding": "gzip", "User-Agent": USER_AGENT})
    for attempt in range(MAX_RETRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    data = gzip.decompress(data)
            return json.loads(data)
        except urllib.error.HTTPError as e:
            # 429 = "demasiadas peticiones": se espera lo que pida el servidor y se reintenta.
            if e.code != 429 or attempt == MAX_RETRIES:
                raise
            wait = e.headers.get("Retry-After")
            sleep(int(wait) if wait and wait.isdigit() else 30 * (attempt + 1))
    raise RuntimeError("no alcanzable")


def list_entities(country: str = "ES") -> dict[str, str]:
    """{LEI: nombre} de todas las entidades de un país con informes ESEF."""
    entities, page = {}, 1
    while True:
        d = _get_json(
            f"/api/filings?filter%5Bcountry%5D={country}&page%5Bsize%5D=200"
            f"&page%5Bnumber%5D={page}&include=entity"
        )
        for inc in d.get("included", []):
            if inc["type"] == "entity":
                entities[inc["attributes"]["identifier"]] = inc["attributes"]["name"]
        if len(d["data"]) < 200:
            return entities
        page += 1


@dataclass(frozen=True)
class Filing:
    period_end: date
    json_url: str


def entity_filings(lei: str) -> list[Filing]:
    """Un informe por ejercicio (si hay varias versiones, la última publicada)."""
    d = _get_json(f"/api/entities/{lei}/filings")
    best: dict[date, tuple[str, str]] = {}
    for f in d.get("data", []):
        a = f["attributes"]
        if not a.get("json_url") or not a.get("period_end"):
            continue
        end = date.fromisoformat(a["period_end"])
        added = a.get("date_added") or ""
        if end not in best or added > best[end][0]:
            best[end] = (added, a["json_url"])
    return sorted((Filing(e, url) for e, (_, url) in best.items()), key=lambda f: f.period_end)


def _parse_period(period: str) -> tuple[date, int | None]:
    """'2025-01-01T00:00:00/2026-01-01T00:00:00' -> (2025-12-31, 365 días).

    En xBRL-JSON las fechas de fin son exclusivas (medianoche del día siguiente).
    """
    if "/" in period:
        start, end = (datetime.fromisoformat(p).date() for p in period.split("/"))
        return end - timedelta(days=1), (end - start).days
    return datetime.fromisoformat(period).date() - timedelta(days=1), None


def parse_facts(doc: dict) -> list[StatementItem]:
    """Extrae del informe las cifras anuales consolidadas de los conceptos que nos interesan."""
    found: dict[tuple[str, date], float] = {}
    for fact in doc.get("facts", {}).values():
        dims = fact.get("dimensions", {})
        concept = dims.get("concept")
        if concept not in IFRS_CONCEPTS:
            continue
        # Solo la cifra total: sin desgloses por segmento, país, etc.
        if any(k not in ("concept", "entity", "period", "unit", "language") for k in dims):
            continue
        if not str(dims.get("unit", "")).startswith("iso4217:"):
            continue
        end, days = _parse_period(dims.get("period", ""))
        if days is not None and not 350 <= days <= 380:  # solo ejercicios completos
            continue
        try:
            found[(concept, end)] = float(fact["value"])
        except (TypeError, ValueError):
            continue
    return [
        StatementItem(IFRS_CONCEPTS[c], PeriodType.ANNUAL, end, c, v)
        for (c, end), v in found.items()
    ]


def fetch_filing(json_url: str) -> list[StatementItem]:
    return parse_facts(_get_json(json_url))


# ---------- Relacionar nuestras empresas con las del registro ESEF ----------

LEGAL_FORMS = re.compile(
    r"\b(s\.?a\.?u?|s\.?l\.?|sa|sau|se|nv|n\.v\.|plc|socimi|sociedad anonima|s\.?m\.?e\.?)\b\.?"
)


def normalize_name(name: str) -> str:
    """'Industria de Diseño Textil, S.A.' -> 'industria de diseno textil'."""
    n = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    n = LEGAL_FORMS.sub(" ", n)
    n = re.sub(r"[^a-z0-9 ]", " ", n)
    return re.sub(r"\s+", " ", n).strip()


def match_entities(
    names: dict[int, str], entities: dict[str, str], threshold: float = 0.86
) -> dict[int, tuple[str, float]]:
    """{id de instrumento: (LEI, parecido)} para los nombres suficientemente parecidos.

    Cada LEI se asigna como mucho a una empresa (la más parecida).
    """
    normalized = {lei: normalize_name(n) for lei, n in entities.items()}
    candidates = []
    for inst_id, name in names.items():
        ours = normalize_name(name)
        for lei, theirs in normalized.items():
            score = SequenceMatcher(None, ours, theirs).ratio()
            shorter = min(ours, theirs, key=len)
            if len(shorter) >= 8 and (ours in theirs or theirs in ours):
                # Uno contiene al otro ("grupo ezentis" / "ezentis"). Con nombres muy cortos no
                # se aplica: "prim" está dentro de muchos nombres que no tienen nada que ver.
                score = max(score, 0.9)
            if score >= threshold:
                candidates.append((score, inst_id, lei))
    result, used = {}, set()
    for score, inst_id, lei in sorted(candidates, reverse=True):
        if inst_id not in result and lei not in used:
            result[inst_id] = (lei, score)
            used.add(lei)
    return result
