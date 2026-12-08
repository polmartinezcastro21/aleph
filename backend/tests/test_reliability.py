from datetime import date

import pytest

from app.analysis.financials import Financials
from app.analysis.history import compare_with_history, valuation_by_year
from app.analysis.reliability import beneish, internal_checks, provider_checks

Y24, Y25 = date(2024, 12, 31), date(2025, 12, 31)


def cuentas(**cambios_2025) -> Financials:
    base = {
        "Total Revenue": 1000.0,
        "Cost Of Revenue": 600.0,
        "Selling General And Administration": 100.0,
        "Reconciled Depreciation": 50.0,
        "Net PPE": 500.0,
        "Accounts Receivable": 100.0,
        "Current Assets": 400.0,
        "Current Liabilities": 300.0,
        "Long Term Debt": 200.0,
        "Total Assets": 1000.0,
        "Total Liabilities Net Minority Interest": 600.0,
        "Stockholders Equity": 400.0,
        "Net Income": 80.0,
        "Operating Cash Flow": 120.0,
        "Capital Expenditure": -40.0,
        "Free Cash Flow": 80.0,
        "Ordinary Shares Number": 100.0,
    }
    return Financials({Y24: dict(base), Y25: base | cambios_2025})


def por_nombre(checks):
    return {c.name.split(" (")[0]: c for c in checks}


def test_cuentas_coherentes():
    checks = por_nombre(internal_checks(cuentas(), market_cap=1000.0, price=10.0))
    assert checks["El balance cuadra"].status == "ok"
    assert checks["Caja libre = flujo operativo - inversión"].status == "ok"
    assert checks["Capitalización ≈ precio × número de acciones"].status == "ok"


def test_capitalizacion_con_acciones_antiguas_es_solo_aviso():
    f = cuentas()
    del f.by_year[Y25]["Ordinary Shares Number"]  # falta el dato del último año
    # Tras una ampliación, la capitalización real es mucho mayor que precio × acciones de 2024.
    check = por_nombre(internal_checks(f, market_cap=2000.0, price=10.0))[
        "Capitalización ≈ precio × número de acciones"
    ]
    assert check.status == "aviso"
    assert "2024" in check.detail


def test_balance_que_no_cuadra():
    f = cuentas(**{"Total Assets": 1300.0})  # sobran 300 en el activo
    checks = por_nombre(internal_checks(f, market_cap=1000.0, price=10.0))
    assert checks["El balance cuadra"].status == "error"


def test_contraste_con_el_proveedor():
    f = cuentas()
    reported = {"reported_revenue": 1050.0, "reported_net_margin": -0.02}
    checks = por_nombre(provider_checks(f, {"net_margin": 0.08}, reported))
    assert checks["Ventas"].status == "ok"  # 5 % de diferencia
    assert checks["Margen neto"].status == "error"  # beneficio frente a pérdida
    assert checks["ROE"].status == "sin_dato"


def test_contraste_con_el_proveedor_diferencias_grandes_son_aviso():
    f = cuentas()
    # Periodos distintos: una diferencia grande es normal, no un error.
    checks = por_nombre(provider_checks(f, {}, {"reported_revenue": 2000.0}))
    assert checks["Ventas"].status == "aviso"
    # Márgenes casi nulos con signo distinto (0,5 % frente a -0,2 %): tampoco es error.
    checks = por_nombre(provider_checks(f, {"net_margin": 0.005}, {"reported_net_margin": -0.002}))
    assert checks["Margen neto"].status != "error"


def test_beneish_empresa_estable_sin_senales():
    r = beneish(cuentas(), sector="Industrials")
    assert r.evaluated == 8
    # Todo igual que el año anterior: índices = 1 y devengos = (80-120)/1000
    expected = -4.84 + 0.92 + 0.528 + 0.404 + 0.892 + 0.115 - 0.172 - 0.327 + 4.679 * -0.04
    assert r.score == pytest.approx(expected)
    assert r.zone == "sin señales"


def test_beneish_senales_de_maquillaje():
    # Ventas +40 %, cobros a clientes disparados y beneficio sin caja detrás.
    f = cuentas(
        **{
            "Total Revenue": 1400.0,
            "Cost Of Revenue": 840.0,
            "Accounts Receivable": 400.0,
            "Net Income": 200.0,
            "Operating Cash Flow": 20.0,
        }
    )
    assert beneish(f, sector="Technology").zone == "posible manipulación"


def test_beneish_no_aplica_a_bancos():
    assert beneish(cuentas(), sector="Financial Services").score is None


def test_valoracion_frente_a_su_historia():
    years = [date(y, 12, 31) for y in range(2021, 2026)]
    f = Financials(
        {
            y: {"Net Income": 100.0, "Ordinary Shares Number": 100.0, "Stockholders Equity": 1000.0}
            for y in years
        }
    )
    # Precio de cierre: 10, 12, 14, 16, 18 → PER 10, 12, 14, 16, 18
    prices = [(y, 10.0 + 2 * i) for i, y in enumerate(years)]
    rows = valuation_by_year(f, prices)
    assert [round(r["pe"]) for r in rows] == [10, 12, 14, 16, 18]

    cmp = compare_with_history({"pe": 9.0}, rows)["pe"]
    assert cmp["median"] == 14
    assert cmp["verdict"] == "más barata que su media"
    assert compare_with_history({"pe": 14.5}, rows)["pe"]["verdict"] == "en su media"
