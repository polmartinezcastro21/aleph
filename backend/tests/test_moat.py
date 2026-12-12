# ruff: noqa: E501 - datos de prueba más legibles en una línea
from datetime import date

from app.analysis import moat
from app.analysis.financials import CONCEPTS, Financials


def cuentas(
    ebit: list[float], revenue: list[float] | None = None, net: list[float] | None = None
) -> Financials:
    revenue = revenue or [500.0] * len(ebit)
    net = net or [e * 0.75 for e in ebit]
    return Financials({
        date(2020 + i, 12, 31): {"EBIT": e, "Tax Rate For Calcs": 0.25, "Invested Capital": 1000.0,
                                 "Total Revenue": revenue[i], "Net Income": net[i], "Stockholders Equity": 800.0}
        for i, e in enumerate(ebit)
    }, CONCEPTS)  # fmt: skip


def test_foso_amplio_con_rentabilidad_alta_y_constante():
    m = moat.moat(cuentas([250, 260, 270, 300, 310]), "Technology")
    assert m.level == "amplio" and m.measure == "ROIC" and m.years == 5
    assert m.median is not None and m.median > 0.19


def test_foso_estrecho_y_ninguno():
    assert moat.moat(cuentas([150, 160, 150, 170]), "Industrials").level == "estrecho"
    assert moat.moat(cuentas([50, 60, 40, 70]), "Industrials").level == "ninguno"


def test_sin_foso_si_pierde_el_margen_aunque_haya_ganado_mucho():
    m = moat.moat(cuentas([300, 300, 280, 100]), "Industrials")
    assert m.level != "amplio" and m.trend == "empeora"


def test_pocos_anos_no_da_veredicto():
    assert moat.moat(cuentas([300, 300, 300]), "Technology").level is None
    assert moat.moat(cuentas([300, 300, 300]), "Technology", min_years=3).level == "amplio"


def test_bancos_usan_roe():
    m = moat.moat(cuentas([0] * 4, net=[150, 150, 150, 150]), "Financial Services")
    assert m.measure == "ROE" and m.level == "amplio"  # 150 / 800 ≈ 19 %


def test_estrellas_exigen_mas_descuento_si_hay_incertidumbre():
    assert moat.stars(75, 100, "baja") == 5  # 25 % de descuento basta con incertidumbre baja
    assert moat.stars(75, 100, "alta") == 4  # pero no con alta (pide un 40 %)
    assert moat.stars(100, 100, "media") == 3
    assert moat.stars(200, 100, "media") == 1
    assert moat.stars(None, 100, "media") is None


def test_incertidumbre_sube_con_modelos_dispares_volatilidad_y_perdidas():
    f = cuentas([100, 100, 100, 100], net=[10, -5, 10, 10])
    level, reasons = moat.uncertainty([10, 40], {"volatility_1y": 0.6, "net_debt_to_ebitda": 4}, f)
    assert level == "muy alta" and len(reasons) == 4
    assert moat.uncertainty([10, 11], {"volatility_1y": 0.2}, cuentas([100] * 4))[0] == "baja"
    r = moat.rate(80, 100, [90, 110], {"volatility_1y": 0.2}, cuentas([100] * 4))
    assert r.stars == 5 and r.buy_below == 80 and r.sell_above == 120
