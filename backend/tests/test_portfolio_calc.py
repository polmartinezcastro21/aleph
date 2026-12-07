from datetime import date

import pytest

from app.models import TransactionType as T
from app.portfolio.calc import (
    OversellError,
    PriceSeries,
    Tx,
    annualize,
    benchmark_history,
    build_positions,
    daily_history,
    time_weighted_returns,
    xirr,
)

D1, D2, D3, D4 = date(2026, 1, 5), date(2026, 1, 6), date(2026, 1, 7), date(2026, 1, 8)


def test_posiciones_a_coste_medio():
    txs = [
        Tx(D1, 1, T.BUY, 10, 100, fees=1),
        Tx(D2, 1, T.BUY, 10, 120, fees=1),
        Tx(D3, 1, T.SELL, 5, 130, fees=1),
        Tx(D4, 1, T.DIVIDEND, 15, 0.5),
    ]
    p = build_positions(txs)[1]
    # Coste: 1001 + 1201 = 2202 por 20 participaciones (110,10 de media)
    # Venta: 5 × 130 - 1 = 649, coste vendido 5 × 110,10 = 550,50 → ganancia 98,50
    assert p.quantity == 15
    assert p.cost_basis == pytest.approx(1651.5)
    assert p.avg_price == pytest.approx(110.1)
    assert p.realized_pnl == pytest.approx(98.5)
    assert p.dividends == pytest.approx(7.5)
    assert p.fees == 3


def test_no_se_puede_vender_mas_de_lo_que_se_tiene():
    with pytest.raises(OversellError):
        build_positions([Tx(D1, 1, T.BUY, 10, 100), Tx(D2, 1, T.SELL, 11, 100)])


def test_compra_y_venta_el_mismo_dia():
    p = build_positions([Tx(D1, 1, T.SELL, 5, 100, id=1), Tx(D1, 1, T.BUY, 5, 100, id=2)])[1]
    assert p.quantity == 0


def test_twr_no_depende_de_las_aportaciones():
    # Día 1: compro 10 a 100. Día 2: sube a 110 (+10 %).
    # Día 3: compro 10 más a 110. Día 4: baja a 99 (-10 %). TWR = 1,1 × 0,9 - 1 = -1 %
    prices = {1: PriceSeries([(D1, 100), (D2, 110), (D3, 110), (D4, 99)])}
    txs = [Tx(D1, 1, T.BUY, 10, 100), Tx(D3, 1, T.BUY, 10, 110)]
    history = daily_history(txs, prices, D4)

    assert [h.value for h in history] == [1000, 1100, 2200, 1980]
    assert [h.invested for h in history] == [1000, 1000, 2100, 2100]
    assert time_weighted_returns(history)[-1] == pytest.approx(-0.01)


def test_usa_el_precio_de_compra_si_el_fondo_aun_no_ha_publicado():
    prices = {1: PriceSeries([(D1, 100)])}  # el precio de D2 aún no está publicado
    history = daily_history([Tx(D2, 1, T.BUY, 10, 105)], prices, D2)
    assert history[-1].value == 1050


def test_xirr_un_10_por_ciento_anual():
    flows = [(date(2025, 1, 1), -1000), (date(2026, 1, 1), 1100)]
    assert xirr(flows) == pytest.approx(0.10, abs=1e-6)


def test_xirr_con_varias_aportaciones():
    # 1000 al principio y 1000 a mitad de año; al final hay 2150.
    flows = [(date(2025, 1, 1), -1000), (date(2025, 7, 2), -1000), (date(2026, 1, 1), 2150)]
    r = xirr(flows)
    # Comprobación: con esa tasa, el valor actual de los flujos es 0.
    npv = sum(a / (1 + r) ** ((d - date(2025, 1, 1)).days / 365) for d, a in flows)
    assert npv == pytest.approx(0, abs=1e-6)
    assert 0.09 < r < 0.11


def test_xirr_sin_datos_suficientes():
    assert xirr([(D1, -1000)]) is None
    assert xirr([(D1, -1000), (D1, 1000)]) is None


def test_anualizar():
    assert annualize(0.21, date(2024, 1, 1), date(2025, 12, 31)) == pytest.approx(0.1, abs=1e-3)
    assert annualize(0.05, date(2026, 1, 1), date(2026, 6, 1)) is None


def test_benchmark_con_el_mismo_instrumento_da_el_mismo_valor():
    series = PriceSeries([(D1, 100), (D2, 110), (D3, 110), (D4, 99)])
    txs = [Tx(D1, 1, T.BUY, 10, 100), Tx(D3, 1, T.BUY, 10, 110)]
    history = daily_history(txs, {1: series}, D4)
    assert benchmark_history(history, series) == pytest.approx([h.value for h in history])
