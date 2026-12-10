from datetime import date, timedelta

import pytest

from app.analysis.financials import Financials
from app.analysis.metrics import (
    MarketData,
    altman_z,
    analyst_view,
    cagr,
    fundamental_metrics,
    piotroski,
    price_metrics,
)

Y23, Y24, Y25 = date(2023, 12, 31), date(2024, 12, 31), date(2025, 12, 31)


def empresa_sana() -> Financials:
    """Empresa inventada que mejora en todo de 2024 a 2025."""
    base = {
        "Total Revenue": 1000.0,
        "Gross Profit": 400.0,
        "Operating Income": 150.0,
        "EBIT": 150.0,
        "EBITDA": 200.0,
        "Net Income": 100.0,
        "Tax Rate For Calcs": 0.25,
        "Interest Expense": 10.0,
        "Total Assets": 2000.0,
        "Total Liabilities Net Minority Interest": 1000.0,
        "Stockholders Equity": 1000.0,
        "Current Assets": 600.0,
        "Current Liabilities": 400.0,
        "Retained Earnings": 500.0,
        "Long Term Debt": 400.0,
        "Total Debt": 500.0,
        "Cash And Cash Equivalents": 100.0,
        "Invested Capital": 1500.0,
        "Ordinary Shares Number": 100.0,
        "Operating Cash Flow": 150.0,
        "Capital Expenditure": -50.0,
        "Free Cash Flow": 100.0,
    }
    y25 = base | {
        "Total Revenue": 1200.0,
        "Gross Profit": 500.0,
        "Net Income": 140.0,
        "Long Term Debt": 350.0,
        "Current Assets": 700.0,
        "Operating Cash Flow": 200.0,
        "Free Cash Flow": 130.0,
        "Stockholders Equity": 1100.0,
    }
    y23 = base | {"Total Revenue": 800.0}
    return Financials({Y23: y23, Y24: base, Y25: y25})


def test_cagr():
    assert cagr(100, 121, 2) == pytest.approx(0.10)
    assert cagr(-5, 10, 2) is None  # con valores negativos no tiene sentido


def test_ratios_basicos():
    m = fundamental_metrics(
        empresa_sana(), MarketData(price=10, market_cap=2800, dividend_rate=0.5)
    )
    assert m["revenue_growth"] == pytest.approx(0.2)
    assert m["revenue_cagr"] == pytest.approx(0.2247, abs=1e-3)  # 800 → 1200 en 2 años
    assert m["net_margin"] == pytest.approx(140 / 1200)
    assert m["roe"] == pytest.approx(140 / 1050)  # sobre el patrimonio medio
    assert m["roic"] == pytest.approx(150 * 0.75 / 1500)
    assert m["net_debt_to_ebitda"] == pytest.approx(400 / 200)
    assert m["pe"] == pytest.approx(20)
    assert m["ev_to_ebitda"] == pytest.approx((2800 + 400) / 200)
    assert m["dividend_yield"] == pytest.approx(0.05)
    assert m["interest_coverage"] == pytest.approx(15)


def test_dividendo_con_lo_pagado_en_el_año():
    f = empresa_sana()
    f.by_year[Y25]["Cash Dividends Paid"] = -112.0  # en el flujo de caja sale en negativo
    m = fundamental_metrics(f, MarketData(price=10, market_cap=2800, dividend_rate=0.1))
    assert m["dividend_yield"] == pytest.approx(0.04)  # 112 / 2800, no 0,1 / 10


def test_dividendo_recortado_confirmado_por_la_fuente():
    """Telefónica: las cuentas reflejan el dividendo viejo; la fuente, el nuevo y lo confirma
    con lo pagado en los últimos 12 meses."""
    f = empresa_sana()
    f.by_year[Y25]["Cash Dividends Paid"] = -280.0
    m = fundamental_metrics(
        f, MarketData(price=10, market_cap=2800, dividend_rate=0.4, trailing_dividend_rate=0.4)
    )
    assert m["dividend_yield"] == pytest.approx(0.04)  # 0,4 / 10, no 280 / 2800


def test_moneda_real_de_las_cuentas():
    from types import SimpleNamespace

    from app.analysis.service import statement_currency

    rates = {"EUR": 1.0, "USD": 0.86, "BRL": 0.16}
    f = empresa_sana()  # ventas 1000 (en dólares)
    snap = SimpleNamespace(reported_revenue=1000 * 0.86 / 0.16)  # la fuente las da en reales
    assert statement_currency("BRL", f, snap, rates) == "USD"
    assert statement_currency("BRL", f, SimpleNamespace(reported_revenue=1100), rates) == "BRL"
    assert statement_currency("BRL", f, None, rates) == "BRL"


def test_crecimiento_del_beneficio_sobre_base_casi_nula():
    f = Financials(
        {
            Y24: {"Total Revenue": 400.0, "Net Income": 0.1},
            Y25: {"Total Revenue": 280.0, "Net Income": 1.4},
        }
    )
    assert fundamental_metrics(f, MarketData())["net_income_growth"] is None


def test_ratios_sin_sentido_no_se_calculan():
    f = Financials(
        {Y25: {"Net Income": -50.0, "Total Revenue": 100.0, "Stockholders Equity": -10.0}}
    )
    m = fundamental_metrics(f, MarketData(market_cap=1000))
    assert m["pe"] is None  # PER con pérdidas no significa nada
    assert m["roe"] is None  # ni ROE con patrimonio negativo
    assert m["revenue_growth"] is None  # solo hay un año


def test_piotroski_empresa_que_mejora():
    r = piotroski(empresa_sana())
    assert r.evaluated == 9
    assert r.score == 9
    assert r.zone == "fuerte"


def test_piotroski_sin_datos_suficientes():
    r = piotroski(Financials({Y25: {"Net Income": 10.0, "Total Assets": 100.0}}))
    assert r.score is None and r.evaluated < 6


def test_altman_z():
    r = altman_z(empresa_sana(), market_cap=2800, sector="Industrials")
    expected = 1.2 * 300 / 2000 + 1.4 * 500 / 2000 + 3.3 * 150 / 2000 + 0.6 * 2.8 + 1200 / 2000
    assert r.score == pytest.approx(expected)  # ≈ 3,06
    assert r.zone == "segura"


def test_altman_z2_para_empresas_no_industriales():
    r = altman_z(empresa_sana(), market_cap=2800, sector="Utilities")
    # Z'' = 6,56·CC/A + 3,26·BR/A + 6,72·EBIT/A + 1,05·Patrimonio/Pasivo
    expected = 6.56 * 300 / 2000 + 3.26 * 500 / 2000 + 6.72 * 150 / 2000 + 1.05 * 1100 / 1000
    assert r.score == pytest.approx(expected)  # ≈ 3,46
    assert r.zone == "segura"
    assert "Z''" in r.note


def test_altman_avisa_si_faltan_las_reservas():
    f = empresa_sana()
    f.by_year[Y25]["Retained Earnings"] = 5.0  # casi nada, con un patrimonio de 1.100
    r = altman_z(f, market_cap=500, sector="Industrials")
    assert r.zone.endswith("(no concluyente)")
    assert "reservas" in r.note


def test_altman_no_aplica_a_bancos():
    r = altman_z(empresa_sana(), market_cap=2800, sector="Financial Services")
    assert r.score is None and "bancos" in r.note


def test_analistas_pocos_y_dispersos():
    v = analyst_view(
        MarketData(
            price=10,
            target_mean=12,
            target_high=15,
            target_low=9,
            buy=1,
            hold=1,
            recommendation_mean=2.2,
        )
    )
    assert v["analyst_count"] == 2
    assert v["upside"] == pytest.approx(0.2)
    assert v["target_dispersion"] == pytest.approx(0.5)
    assert v["consensus"] == "compra"
    assert v["coverage_reliability"].startswith("muy baja")


def test_metricas_de_precio():
    hoy = date(2026, 12, 8)
    # Sube 1 % cada día hábil durante 2 años, con una caída del 30 % en medio.
    prices, p = [], 100.0
    for i in range(730, -1, -1):
        d = hoy - timedelta(days=i)
        if d.weekday() >= 5:
            continue
        p = p * 0.7 if i == 400 else p * 1.001
        prices.append((d, p))
    m = price_metrics(prices, hoy)
    assert m["max_drawdown_5y"] == pytest.approx(-0.3, abs=1e-3)
    assert m["return_12m"] == pytest.approx(1.001**261 - 1, rel=0.01)
    assert m["volatility_1y"] is not None and m["volatility_1y"] < 0.01
