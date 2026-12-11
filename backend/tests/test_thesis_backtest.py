# ruff: noqa: E501 - datos de prueba más legibles en una línea
from datetime import date, timedelta

from app.analysis.financials import CONCEPTS, Financials
from app.lab.experiments import Prices
from app.lab.scores_backtest import Company
from app.lab.thesis_backtest import backtest

START = date(2023, 4, 30)


def empresa(i: int) -> Company:
    """La mitad sanas (caja libre positiva, sin dilución) y la mitad no; las sanas suben más."""
    sana = i % 2 == 0
    year = {
        "Total Revenue": 1000.0, "Net Income": 50.0, "EBITDA": 150.0, "EBIT": 100.0,
        "Free Cash Flow": 60.0 if sana else -80.0, "Total Debt": 100.0 if sana else 900.0,
        "Cash And Cash Equivalents": 50.0, "Stockholders Equity": 600.0 if sana else 20.0,
        "Total Assets": 1500.0, "Current Assets": 500.0, "Current Liabilities": 300.0 if sana else 700.0,
        "Interest Expense": 5.0 if sana else 80.0, "Retained Earnings": 300.0,
    }  # fmt: skip
    years = {date(2020 + k, 12, 31): dict(year) for k in range(3)}
    for k, y in enumerate(sorted(years)):
        years[y]["Ordinary Shares Number"] = 100.0 if sana else 100.0 * (1.2**k)
    f = Financials(years, CONCEPTS)
    days = [START - timedelta(days=400) + timedelta(days=d) for d in range(800)]
    later = 1.25 if sana else 0.85
    values = [10.0 if d <= START else 10.0 * later for d in days]
    return Company(f, "Industrials", Prices(list(zip(days, values, strict=True))))


def test_las_sanas_lo_hacen_mejor_que_las_que_fallan_la_prueba():
    r = backtest({i: empresa(i) for i in range(40)}, [START], date(2024, 6, 1))
    g = r["groups"]
    assert g["Números sólidos"]["n"] == 20 and g["Mixta"]["n"] == 20  # 5 fallos: «Mixta»
    assert g["Números sólidos"]["mean"] > g["Mixta"]["mean"]
    assert r["summary"]["mean_ic"] > 0.5
