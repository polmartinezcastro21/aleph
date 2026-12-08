from datetime import date

import pytest

from app.analysis.financials import Financials
from app.analysis.metrics import MarketData, fundamental_metrics
from app.market_data.fx import latest_rates, update_fx


def test_convertir_cuentas_respeta_partidas_que_no_son_dinero():
    f = Financials({date(2025, 12, 31): {"Net Income": 1000.0, "Ordinary Shares Number": 50.0}})
    eur = f.converted(0.05)  # p. ej. de pesos mexicanos a euros
    assert eur.latest("net_income") == pytest.approx(50)
    assert eur.latest("shares") == 50  # las acciones no se convierten


def test_sin_convertir_el_per_sale_absurdo():
    # Beneficio de 1.000 millones de pesos, capitalización de 1.000 millones de euros.
    f = Financials({date(2025, 12, 31): {"Net Income": 1e9}})
    m = MarketData(market_cap=1e9)
    assert fundamental_metrics(f, m)["pe"] == pytest.approx(1)  # mal: mezcla monedas
    assert fundamental_metrics(f.converted(0.05), m)["pe"] == pytest.approx(20)  # bien


def test_descarga_incremental_de_tipos_de_cambio(session):
    calls = []

    def fake_download(currency, start):
        calls.append((currency, start))
        return [(date(2026, 12, 1), 0.9), (date(2026, 12, 2), 0.91)]

    update_fx(session, {"USD", "EUR", None}, download=fake_download)
    assert calls == [("USD", None)]  # el euro no se descarga
    assert latest_rates(session)["USD"] == pytest.approx(0.91)
    update_fx(session, {"USD"}, download=fake_download)
    assert calls[-1] == ("USD", date(2026, 11, 25))  # vuelve a pedir la última semana
