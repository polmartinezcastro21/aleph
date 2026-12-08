"""Fuente de datos: Yahoo Finance (gratuita, a través de la librería yfinance)."""

import math
import re
from datetime import date

import yfinance as yf

from app.market_data.provider import InstrumentInfo, InstrumentNotFound, PriceBar
from app.models import InstrumentType

ISIN_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")

QUOTE_TYPES = {
    "MUTUALFUND": InstrumentType.FUND,
    "ETF": InstrumentType.ETF,
    "EQUITY": InstrumentType.STOCK,
    "INDEX": InstrumentType.INDEX,
}


def is_isin(text: str) -> bool:
    return bool(ISIN_RE.match(text.upper()))


class YahooProvider:
    name = "yahoo"

    def find(self, query: str) -> InstrumentInfo:
        query = query.strip().upper()
        if not is_isin(query):
            return self._info(query)

        # Un ISIN puede cotizar en varias bolsas: se prefiere la cotización en euros.
        candidates = [q["symbol"] for q in yf.Search(query, max_results=10).quotes if "symbol" in q]
        if not candidates:
            raise InstrumentNotFound(f"Yahoo no encuentra el ISIN {query}")
        infos = []
        for symbol in candidates:
            try:
                infos.append(self._info(symbol, isin=query))
            except InstrumentNotFound:
                continue
        if not infos:
            raise InstrumentNotFound(f"Ninguna cotización válida para el ISIN {query}")
        return next((i for i in infos if i.currency == "EUR"), infos[0])

    def _info(self, ticker: str, isin: str | None = None) -> InstrumentInfo:
        try:
            info = yf.Ticker(ticker).info
        except Exception as e:  # yfinance lanza errores variados si el ticker no existe
            raise InstrumentNotFound(f"Yahoo no encuentra {ticker}: {e}") from e
        quote_type = QUOTE_TYPES.get(info.get("quoteType", ""))
        name = info.get("longName") or info.get("shortName")
        if quote_type is None or not name:
            raise InstrumentNotFound(f"{ticker} no es un fondo, ETF o acción reconocible")
        return InstrumentInfo(
            ticker=ticker,
            name=name,
            type=quote_type,
            currency=(info.get("currency") or "EUR").upper(),
            market=info.get("exchange"),
            isin=isin,
        )

    def history(self, ticker: str, start: date | None) -> list[PriceBar]:
        t = yf.Ticker(ticker)
        if start is None:
            df = t.history(period="max", auto_adjust=False)
        else:
            df = t.history(start=start.isoformat(), auto_adjust=False)
        bars = []
        for ts, row in df.iterrows():
            close = float(row["Close"])
            adj = row.get("Adj Close")
            adj = float(adj) if adj is not None and not math.isnan(float(adj)) else None
            bars.append(PriceBar(date=ts.date(), close=close, adj_close=adj))
        return bars
