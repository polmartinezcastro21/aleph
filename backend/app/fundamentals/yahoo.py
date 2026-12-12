"""Fundamentales desde Yahoo Finance (yfinance)."""

import math
import re

import pandas as pd
import yfinance as yf

from app.fundamentals.provider import (
    CompanyData,
    Estimate,
    Profile,
    Snapshot,
    StatementItem,
    UniverseEntry,
)
from app.models import PeriodType, Statement

UNIVERSES = {
    # Bolsa de Madrid (Mercado Continuo)
    "es": yf.EquityQuery(
        "and",
        [yf.EquityQuery("eq", ["region", "es"]), yf.EquityQuery("is-in", ["exchange", "MCE"])],
    ),
    # Las mayores de EE. UU. (más de 150.000 millones de dólares), en NYSE y Nasdaq.
    "us": yf.EquityQuery(
        "and",
        [
            yf.EquityQuery("eq", ["region", "us"]),
            yf.EquityQuery("is-in", ["exchange", "NMS", "NYQ"]),
            yf.EquityQuery("gt", ["intradaymarketcap", 150e9]),
        ],
    ),
}

# Europa: el buscador de Yahoo mezcla empresas extranjeras que también cotizan en bolsas
# europeas (Apple en Viena...), así que se usa la lista del Euro Stoxx 50, las 50 mayores de la
# zona euro. Su composición cambia poco; revisarla de vez en cuando.
EURO_STOXX_50 = {
    "ADS.DE": "adidas", "ADYEN.AS": "Adyen", "AD.AS": "Ahold Delhaize",
    "AI.PA": "Air Liquide", "AIR.PA": "Airbus", "ALV.DE": "Allianz",
    "ABI.BR": "AB InBev", "ARGX.BR": "argenx", "ASML.AS": "ASML", "CS.PA": "AXA",
    "BAS.DE": "BASF", "BAYN.DE": "Bayer", "SAN.MC": "Banco Santander", "BBVA.MC": "BBVA",
    "BMW.DE": "BMW", "BNP.PA": "BNP Paribas", "DB1.DE": "Deutsche Börse",
    "DBK.DE": "Deutsche Bank", "DHL.DE": "DHL Group", "DTE.DE": "Deutsche Telekom",
    "ENEL.MI": "Enel", "ENI.MI": "Eni", "EL.PA": "EssilorLuxottica", "RACE.MI": "Ferrari",
    "IBE.MC": "Iberdrola", "ITX.MC": "Inditex", "IFX.DE": "Infineon", "INGA.AS": "ING",
    "ISP.MI": "Intesa Sanpaolo", "OR.PA": "L'Oréal", "MC.PA": "LVMH",
    "MBG.DE": "Mercedes-Benz", "MUV2.DE": "Munich Re", "NDA-FI.HE": "Nordea",
    "PRX.AS": "Prosus", "RMS.PA": "Hermès", "RHM.DE": "Rheinmetall", "SAF.PA": "Safran",
    "SAN.PA": "Sanofi", "SAP.DE": "SAP", "SU.PA": "Schneider Electric", "SIE.DE": "Siemens",
    "ENR.DE": "Siemens Energy", "SGO.PA": "Saint-Gobain", "STLAM.MI": "Stellantis",
    "TTE.PA": "TotalEnergies", "UCG.MI": "UniCredit", "DG.PA": "Vinci",
    "VOW3.DE": "Volkswagen", "WKL.AS": "Wolters Kluwer",
}  # fmt: skip

# Derechos de suscripción (temporales) y otras clases que no son la acción ordinaria.
EXCLUDED_TICKER = re.compile(r"-(D|P)\.MC$")

STATEMENTS = {
    (Statement.INCOME, PeriodType.ANNUAL): "income_stmt",
    (Statement.BALANCE, PeriodType.ANNUAL): "balance_sheet",
    (Statement.CASHFLOW, PeriodType.ANNUAL): "cashflow",
    (Statement.INCOME, PeriodType.QUARTERLY): "quarterly_income_stmt",
    (Statement.BALANCE, PeriodType.QUARTERLY): "quarterly_balance_sheet",
    (Statement.CASHFLOW, PeriodType.QUARTERLY): "quarterly_cashflow",
}

# Campo de Yahoo -> columna de MarketSnapshot
SNAPSHOT_FIELDS = {
    "currentPrice": "price",
    "marketCap": "market_cap",
    "enterpriseValue": "enterprise_value",
    "sharesOutstanding": "shares_outstanding",
    "trailingPE": "trailing_pe",
    "forwardPE": "forward_pe",
    "priceToBook": "price_to_book",
    "enterpriseToEbitda": "ev_to_ebitda",
    "dividendRate": "dividend_rate",
    "trailingAnnualDividendRate": "trailing_dividend_rate",
    "beta": "beta",
    "numberOfAnalystOpinions": "analyst_count",
    "targetMeanPrice": "target_mean",
    "targetMedianPrice": "target_median",
    "targetHighPrice": "target_high",
    "targetLowPrice": "target_low",
    "recommendationMean": "recommendation_mean",
    "totalRevenue": "reported_revenue",
    "ebitda": "reported_ebitda",
    "profitMargins": "reported_net_margin",
    "operatingMargins": "reported_operating_margin",
    "returnOnEquity": "reported_roe",
    "debtToEquity": "reported_debt_to_equity",
    "totalDebt": "reported_total_debt",
    "totalCash": "reported_total_cash",
    "freeCashflow": "reported_free_cashflow",
    "revenueGrowth": "reported_revenue_growth",
}


def _number(x) -> float | None:
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(x) or math.isinf(x) else x


def statement_items(df: pd.DataFrame, statement: Statement, period: PeriodType):
    """Convierte una tabla de yfinance (partidas × fechas) en filas sueltas."""
    if df is None or df.empty:
        return
    for period_end, column in df.items():
        for item, value in column.items():
            v = _number(value)
            if v is not None:
                yield StatementItem(statement, period, period_end.date(), str(item), v)


ESTIMATE_PERIODS = ("0q", "+1q", "0y", "+1y")


def _table(t, attr: str):
    try:
        df = getattr(t, attr)
        return df if df is not None and not df.empty else None
    except Exception:  # noqa: BLE001 - las previsiones son opcionales
        return None


def _cell(df, period: str, column: str):
    if df is None or period not in df.index or column not in df.columns:
        return None
    return _number(df.loc[period, column])


def estimates(t) -> list[Estimate]:
    """Previsiones de los analistas y cómo han cambiado (tendencia y revisiones)."""
    eps, rev = _table(t, "earnings_estimate"), _table(t, "revenue_estimate")
    trend, revisions = _table(t, "eps_trend"), _table(t, "eps_revisions")
    if eps is None and rev is None and trend is None:
        return []
    out = []
    for p in ESTIMATE_PERIODS:
        values = {
            "analysts": _cell(eps, p, "numberOfAnalysts"),
            "eps_avg": _cell(eps, p, "avg"),
            "eps_low": _cell(eps, p, "low"),
            "eps_high": _cell(eps, p, "high"),
            "eps_growth": _cell(eps, p, "growth"),
            "revenue_avg": _cell(rev, p, "avg") or None,  # la fuente pone 0 cuando no hay
            "revenue_growth": _cell(rev, p, "growth"),
            "eps_7d": _cell(trend, p, "7daysAgo"),
            "eps_30d": _cell(trend, p, "30daysAgo"),
            "eps_60d": _cell(trend, p, "60daysAgo"),
            "eps_90d": _cell(trend, p, "90daysAgo"),
            "up_7d": _cell(revisions, p, "upLast7days"),
            "up_30d": _cell(revisions, p, "upLast30days"),
            "down_7d": _cell(revisions, p, "downLast7Days"),
            "down_30d": _cell(revisions, p, "downLast30days"),
        }
        if all(v is None for v in values.values()):
            continue
        for k in ("analysts", "up_7d", "up_30d", "down_7d", "down_30d"):
            if values[k] is not None:
                values[k] = int(values[k])
        cur = eps if eps is not None and "currency" in eps.columns and p in eps.index else None
        values["currency"] = str(cur.loc[p, "currency"]) if cur is not None else None
        out.append(Estimate(p, values))
    return out


def insiders(t) -> list[dict]:
    """Operaciones de directivos y consejeros (las que tenga la fuente)."""
    df = _table(t, "insider_transactions")
    if df is None:
        return []
    out = []
    for _, r in df.iterrows():
        start = r.get("Start Date")
        if start is None or str(start) in ("NaT", "nan"):
            continue
        out.append({
            "date": start.date() if hasattr(start, "date") else start,
            "insider": str(r.get("Insider") or "")[:200],
            "position": (str(r.get("Position") or "") or None),
            "shares": _number(r.get("Shares")),
            "value": _number(r.get("Value")),
            "text": (str(r.get("Text") or "") or None),
        })  # fmt: skip
    return out


def calendar(t) -> dict:
    try:
        cal = t.calendar or {}
    except Exception:  # noqa: BLE001
        return {}
    earnings = cal.get("Earnings Date")
    if isinstance(earnings, list):
        earnings = earnings[0] if earnings else None
    return {"next_earnings": earnings, "ex_dividend_date": cal.get("Ex-Dividend Date")}


class YahooFundamentals:
    name = "yahoo"

    def universe(self, code: str) -> list[UniverseEntry]:
        if code == "eu":
            return [UniverseEntry(t, n, None, "EUR") for t, n in EURO_STOXX_50.items()]
        query = UNIVERSES[code]
        entries, offset, names = [], 0, set()
        while True:
            page = yf.screen(query, size=250, offset=offset, sortField="intradaymarketcap")
            quotes = page.get("quotes", [])
            for q in quotes:
                ticker = q.get("symbol", "")
                cap = _number(q.get("marketCap"))
                if q.get("quoteType") != "EQUITY" or EXCLUDED_TICKER.search(ticker) or not cap:
                    continue
                name = q.get("longName") or q.get("shortName") or ticker
                if name in names:  # otra clase de acciones de la misma empresa (GOOG y GOOGL)
                    continue
                names.add(name)
                entries.append(UniverseEntry(ticker, name, cap, q.get("currency") or "EUR"))
            if len(quotes) < 250:
                return entries
            offset += 250

    def company(self, ticker: str) -> CompanyData:
        t = yf.Ticker(ticker)
        info = t.info or {}

        values = {col: _number(info.get(field)) for field, col in SNAPSHOT_FIELDS.items()}
        if values["analyst_count"] is not None:
            values["analyst_count"] = int(values["analyst_count"])
        try:
            rec = t.recommendations  # filas por mes: 0m = mes actual
            if rec is not None and not rec.empty:
                current = rec.iloc[0]
                for col in ("strongBuy", "buy", "hold", "sell", "strongSell"):
                    key = re.sub(r"(?<!^)([A-Z])", r"_\1", col).lower()
                    values[key] = int(current.get(col, 0))
        except Exception:  # noqa: BLE001 - las recomendaciones son opcionales
            pass

        profile = Profile(
            sector=info.get("sector"),
            industry=info.get("industry"),
            country=info.get("country"),
            employees=info.get("fullTimeEmployees"),
            website=info.get("website"),
            summary=info.get("longBusinessSummary"),
            financial_currency=info.get("financialCurrency"),
        )

        items: list[StatementItem] = []
        for (statement, period), attr in STATEMENTS.items():
            try:
                items.extend(statement_items(getattr(t, attr), statement, period))
            except Exception:  # noqa: BLE001 - si falta una tabla se sigue con las demás
                continue
        return CompanyData(
            profile, Snapshot(values), items, estimates(t), calendar(t), insiders(t)
        )
