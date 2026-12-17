# ruff: noqa: E501 - frases largas en español, más claras en una línea
"""Comprobar con OpenFIGI que cada fondo es de verdad el de su ISIN.

OpenFIGI (de Bloomberg, gratis y sin clave) da, para cada ISIN, su nombre oficial y sus
cotizaciones en cada bolsa. Yahoo a veces devuelve otra clase u otro fondo para un ISIN; aquí se
detecta:
- En un ETF, su cotización en Yahoo (p. ej. SXR8.DE) tiene que estar entre las de su ISIN.
- En un fondo (Yahoo los llama «0P…»), su nombre tiene que parecerse al nombre oficial.

Límite sin clave: 25 consultas por minuto, 10 ISIN por consulta.
"""

import json
import re
import time
import urllib.request
from difflib import SequenceMatcher

URL = "https://api.openfigi.com/v3/mapping"
BATCH = 10
PAUSE = 2.6  # segundos entre consultas (para no pasar de 25 por minuto)



def _post(body: list[dict]) -> list[dict]:
    req = urllib.request.Request(
        URL,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.load(r)


def lookup(isins: list[str], post=_post, sleep=time.sleep) -> dict[str, dict]:
    """{isin: {"name": nombre oficial, "tickers": {cotizaciones}}} (sin entrada si OpenFIGI no lo conoce)."""
    out: dict[str, dict] = {}
    for start in range(0, len(isins), BATCH):
        if start:
            sleep(PAUSE)
        chunk = isins[start : start + BATCH]
        answer = post([{"idType": "ID_ISIN", "idValue": i} for i in chunk])
        for isin, item in zip(chunk, answer, strict=False):
            rows = item.get("data") or []
            if rows:
                out[isin] = {
                    "name": rows[0].get("name") or "",
                    "tickers": {r["ticker"].upper() for r in rows if r.get("ticker")},
                }
    return out


# Qué mercado dice un nombre, aunque esté abreviado («WLD», «JPAN», «EMRGNG», «BD»…).
MARKETS = {
    "sp500": r"s&p ?500|sp ?50|u\.?s\.? 500|us 500",
    "nasdaq": r"nasdaq|eqqq",
    "allworld": r"all.?world|acwi|all cap",
    "world": r"world|wld|wrld|glb stk|global st|dev(eloped)? w|\bdw\b",
    "japan": r"japan|jpn|jpan",
    "emerging": r"emerg|em mkts|emrgng|\bem\b",
    "eurozone": r"eurozone|€z|\bezn?\b|\bemu\b|euro stoxx",
    "europe": r"europe|europ|eurp",
    "pacific": r"pacific|\bpac\b|asia",
    "bond": r"bond|\bbd\b|\bbnd\b|govt|\bgov\b|gvt|aggregate|\bagg\b|invm grd|investment grade|corp|credit",
    "gold": r"gold",
    "small": r"small|sm cap|russell 2000",
}


def markets(name: str) -> set[str]:
    n = name.lower()
    found = {k for k, rx in MARKETS.items() if re.search(rx, n)}
    if "eurozone" in found:
        found.discard("europe")
    if "allworld" in found:
        found.discard("world")
    return found


def _same_fund(yahoo_name: str, official: str) -> bool:
    a, b = markets(yahoo_name), markets(official)
    if a and b:
        return a == b
    # Sin pistas de mercado en alguno de los dos: que se parezcan bastante.
    clean = lambda x: re.sub(r"[^a-z]", "", x.lower())  # noqa: E731
    return SequenceMatcher(None, clean(yahoo_name), clean(official)).ratio() >= 0.6


def check(
    yahoo_ticker: str, yahoo_name: str, figi: dict | None, isin: str = ""
) -> tuple[str | None, str | None]:
    """("ok" | "dudoso" | None, explicación)."""
    if not figi:
        return None, None
    official = figi["name"]
    ticker = yahoo_ticker.upper()
    # ETF con una cotización de verdad (no un código «0P…» de fondo ni el propio ISIN): tiene que
    # estar entre las de este ISIN.
    if not ticker.startswith("0P") and not (isin and isin.upper() in ticker):
        if ticker.split(".")[0] in figi["tickers"]:
            return "ok", None
        return (
            "dudoso",
            f"La cotización {yahoo_ticker} no aparece entre las de este ISIN ({official}): sus precios podrían ser de otra clase u otro fondo.",
        )
    if _same_fund(yahoo_name, official):
        return "ok", None
    return (
        "dudoso",
        f"El nombre oficial de este ISIN es «{official}» y Yahoo da «{yahoo_name}»: los datos podrían ser de otro fondo.",
    )
