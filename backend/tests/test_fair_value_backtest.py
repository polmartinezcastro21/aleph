from datetime import date, timedelta

from app.analysis.financials import CONCEPTS, Financials
from app.lab.experiments import Prices
from app.lab.fair_value_backtest import backtest
from app.lab.scores_backtest import Company

START = date(2023, 4, 30)


def empresa(i: int) -> Company:
    """Empresas inventadas: misma caja libre, distinto precio. Las baratas (precio bajo) suben
    después más que las caras, así que el valor justo debería "acertar"."""
    year = {
        "Total Revenue": 1000.0, "Net Income": 100.0, "EBITDA": 200.0, "Free Cash Flow": 100.0,
        "Total Debt": 100.0, "Cash And Cash Equivalents": 100.0, "Stockholders Equity": 800.0,
        "Total Assets": 1500.0, "Ordinary Shares Number": 100.0,
    }  # fmt: skip
    f = Financials({date(2022, 12, 31): year, date(2021, 12, 31): dict(year)}, CONCEPTS)
    price0 = 5.0 + i  # de 5 a 44 €
    later = price0 * (1.3 - 0.015 * i)  # las baratas suben un 30 %, las caras bajan
    days = [START - timedelta(days=400) + timedelta(days=d) for d in range(800)]
    values = [price0 if d <= START else later for d in days]
    return Company(f, "Industrials", Prices(list(zip(days, values, strict=True))))


def test_el_valor_justo_acierta_si_las_baratas_suben_mas():
    companies = {i: empresa(i) for i in range(40)}
    r = backtest(companies, [START], date(2024, 6, 1))
    (p,) = r["periods"]
    assert p["companies"] == 40
    g = r["groups"]
    assert g["infravalorada"]["mean"] > g["sobrevalorada"]["mean"]
    assert r["summary"]["mean_ic"] > 0.5
    assert r["summary"]["hit_rate"] == 1.0
