# ruff: noqa: E501 - direcciones largas de las fuentes
"""Descarga de cada fuente del panel macro. Cada función devuelve [(fecha, valor)] ordenada."""

import csv
import io
import json
import urllib.request
from datetime import date, timedelta

from app.macro import Series

Points = list[tuple[date, float]]
UA = {"User-Agent": "Aleph (app personal)"}


def _get(url: str, timeout: int = 30, headers: dict | None = None) -> bytes:
    req = urllib.request.Request(url, headers=headers or UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _day(text: str) -> date:
    """'2026-11-03', '2026-11' (mensual: día 1)."""
    return date.fromisoformat(text if len(text) == 10 else f"{text[:7]}-01")


def parse_ecb(raw: bytes) -> Points:
    out = []
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8"))):
        if row.get("OBS_VALUE"):
            out.append((_day(row["TIME_PERIOD"]), float(row["OBS_VALUE"])))
    return sorted(out)


def parse_fred(raw: bytes) -> Points:
    out = []
    for row in csv.reader(io.StringIO(raw.decode("utf-8"))):
        if len(row) == 2 and row[1] not in ("", ".") and row[0][:1].isdigit():
            out.append((date.fromisoformat(row[0]), float(row[1])))
    return sorted(out)


def parse_eurostat(raw: bytes) -> Points:
    """JSON-stat con una sola serie: el índice de cada valor es el del mes."""
    d = json.loads(raw)
    times = d["dimension"]["time"]["category"]["index"]  # {"2026-11": 142, ...}
    values = d.get("value", {})
    return sorted((_day(t), float(values[str(i)])) for t, i in times.items() if str(i) in values)


def year_over_year(points: Points) -> Points:
    """De un índice de precios mensual a su variación en 12 meses (en %)."""
    by_month = {(d.year, d.month): v for d, v in points}
    return [
        (d, round((v / by_month[(d.year - 1, d.month)] - 1) * 100, 2))
        for d, v in points
        if (d.year - 1, d.month) in by_month
    ]


def fetch(s: Series, since: date) -> Points:
    if s.source == "ecb":
        url = f"https://data-api.ecb.europa.eu/service/data/{s.code}?format=csvdata&startPeriod={since.isoformat()}"
        return parse_ecb(_get(url))
    if s.source == "fred":
        start = since - timedelta(days=400) if s.code == "CPIAUCSL" else since
        # FRED es lenta y no contesta a todos los navegadores: se identifica como curl.
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={s.code}&cosd={start}"
        pts = parse_fred(_get(url, timeout=90, headers={"User-Agent": "curl/8.0"}))
        return [p for p in year_over_year(pts) if p[0] >= since] if s.code == "CPIAUCSL" else pts
    if s.source == "eurostat":
        dataset, geo = s.code.split(":")
        base = f"https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/{dataset}?geo={geo}&sinceTimePeriod={since:%Y-%m}"
        extra = (
            "&unit=RCH_A&coicop18=TOTAL"
            if dataset == "prc_hicp_minr"
            else "&s_adj=SA&age=TOTAL&sex=T&unit=PC_ACT"
        )
        return parse_eurostat(_get(base + extra))
    if s.source == "yahoo":
        import yfinance as yf

        hist = yf.Ticker(s.code).history(start=since.isoformat(), interval="1d", auto_adjust=False)
        return [(ts.date(), float(v)) for ts, v in hist["Close"].items() if v == v]  # sin NaN
    raise ValueError(f"Fuente desconocida: {s.source}")
