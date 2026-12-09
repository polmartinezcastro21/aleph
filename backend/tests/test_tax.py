from datetime import date

import pytest

from app.models import TransactionType as T
from app.portfolio.calc import OversellError
from app.tax.fifo import TaxEvent, add_months, compute
from app.tax.irpf import YearInput, compute_years, marginal_rate, tax_on

STOCK, FUND = 1, 2
KINDS = {STOCK: "stock", FUND: "fund", 3: "fund"}


def ev(id_, day, inst, type_, qty, price, fees=0.0, group=None, withholding=0.0):
    return TaxEvent(id_, day, inst, type_, qty, qty * price, fees, withholding, group)


def test_fifo_vende_primero_lo_mas_antiguo_con_comisiones():
    r = compute(
        [
            ev(1, date(2024, 1, 10), STOCK, T.BUY, 10, 100, fees=5),
            ev(2, date(2024, 6, 1), STOCK, T.BUY, 10, 120),
            ev(3, date(2025, 3, 1), STOCK, T.SELL, 15, 130, fees=3),
        ],
        KINDS,
    )
    (d,) = r.disposals
    assert d.cost == pytest.approx(1005 + 600)  # lote 1 entero + la mitad del lote 2
    assert d.proceeds == pytest.approx(1950 - 3)
    assert d.gain == pytest.approx(342)
    assert [lot.acquired for lot in d.lots] == [date(2024, 1, 10), date(2024, 6, 1)]
    (left,) = r.open_lots
    assert left.quantity == pytest.approx(5) and left.cost == pytest.approx(600)


def test_vender_mas_de_lo_que_hay_da_error():
    with pytest.raises(OversellError):
        compute([ev(1, date(2025, 1, 1), STOCK, T.SELL, 1, 10)], KINDS)


def test_traspaso_no_tributa_y_hereda_fecha_y_coste():
    r = compute(
        [
            ev(1, date(2020, 5, 1), FUND, T.BUY, 100, 10),
            ev(2, date(2024, 2, 1), FUND, T.TRANSFER_OUT, 100, 15, group=2),
            ev(3, date(2024, 2, 1), 3, T.TRANSFER_IN, 50, 30, group=2),
            ev(4, date(2025, 7, 1), 3, T.SELL, 50, 40),
        ],
        KINDS,
    )
    (t,) = r.transfers
    assert t.value == pytest.approx(1500) and t.cost == pytest.approx(1000)
    (d,) = r.disposals  # solo la venta final: el traspaso no genera ganancia
    assert d.instrument_id == 3
    assert d.cost == pytest.approx(1000)
    assert d.gain == pytest.approx(1000)
    assert d.lots[0].acquired == date(2020, 5, 1)
    assert d.lots[0].origin_instrument_id == FUND


def test_perdida_aplazada_por_recompra_posterior_y_liberada_al_vender():
    r = compute(
        [
            ev(1, date(2025, 1, 1), STOCK, T.BUY, 10, 100),
            ev(2, date(2025, 3, 1), STOCK, T.SELL, 10, 80),  # pierde 200
            ev(3, date(2025, 4, 10), STOCK, T.BUY, 10, 85),  # recompra dentro de los dos meses
            ev(4, date(2026, 2, 1), STOCK, T.SELL, 10, 90),
        ],
        KINDS,
    )
    first, second = r.disposals
    assert first.gain == pytest.approx(-200)
    assert first.blocked_loss == pytest.approx(-200)
    assert first.taxable == pytest.approx(0)
    assert second.gain == pytest.approx(50)
    assert second.released_loss == pytest.approx(-200)
    assert second.taxable == pytest.approx(-150)


def test_perdida_aplazada_por_compra_anterior_que_sigue_en_cartera():
    r = compute(
        [
            ev(1, date(2025, 1, 1), STOCK, T.BUY, 10, 100),
            ev(2, date(2025, 2, 20), STOCK, T.BUY, 5, 70),
            ev(3, date(2025, 3, 1), STOCK, T.SELL, 10, 80),  # vende el lote de enero
        ],
        KINDS,
    )
    (d,) = r.disposals
    assert d.gain == pytest.approx(-200)
    assert d.blocked_loss == pytest.approx(-100)  # solo 5 de las 10 tienen recompra
    assert d.taxable == pytest.approx(-100)


def test_recompra_fuera_de_plazo_no_aplaza():
    r = compute(
        [
            ev(1, date(2025, 1, 1), STOCK, T.BUY, 10, 100),
            ev(2, date(2025, 3, 1), STOCK, T.SELL, 10, 80),
            ev(3, date(2025, 6, 1), STOCK, T.BUY, 10, 85),  # tres meses después: no cuenta
        ],
        KINDS,
    )
    assert r.disposals[0].taxable == pytest.approx(-200)


def test_en_fondos_el_plazo_es_un_ano():
    r = compute(
        [
            ev(1, date(2025, 1, 1), FUND, T.BUY, 10, 100),
            ev(2, date(2025, 3, 1), FUND, T.SELL, 10, 80),
            ev(3, date(2025, 9, 1), FUND, T.BUY, 10, 85),
        ],
        KINDS,
    )
    assert r.disposals[0].blocked_loss == pytest.approx(-200)


def test_ganancias_no_se_aplazan():
    r = compute(
        [
            ev(1, date(2025, 1, 1), STOCK, T.BUY, 10, 100),
            ev(2, date(2025, 3, 1), STOCK, T.SELL, 10, 120),
            ev(3, date(2025, 3, 10), STOCK, T.BUY, 10, 121),
        ],
        KINDS,
    )
    assert r.disposals[0].taxable == pytest.approx(200)


def test_dividendos_y_traspaso_sin_pareja():
    r = compute(
        [
            ev(1, date(2025, 1, 1), STOCK, T.BUY, 10, 100),
            ev(2, date(2025, 6, 1), STOCK, T.DIVIDEND, 10, 2, fees=1, withholding=3.8),
            ev(3, date(2025, 7, 1), FUND, T.TRANSFER_IN, 5, 10, group=99),
        ],
        KINDS,
    )
    (dv,) = r.dividends
    assert dv.gross == pytest.approx(20) and dv.withholding == pytest.approx(3.8)
    assert any("sin su salida" in w for w in r.warnings)


def test_sumar_meses():
    assert add_months(date(2025, 3, 31), 1) == date(2025, 4, 30)
    assert add_months(date(2025, 3, 31), -1) == date(2025, 2, 28)
    assert add_months(date(2025, 11, 15), 2) == date(2026, 1, 15)


def test_escala_del_ahorro():
    assert tax_on(10_000, 2025) == pytest.approx(6_000 * 0.19 + 4_000 * 0.21)
    assert tax_on(400_000, 2025) == pytest.approx(1_140 + 9_240 + 34_500 + 27_000 + 30_000)
    assert tax_on(400_000, 2024) == pytest.approx(1_140 + 9_240 + 34_500 + 27_000 + 28_000)
    assert marginal_rate(3_000, 2025) == 0.19
    assert marginal_rate(60_000, 2025) == 0.23


def test_compensacion_del_25_y_arrastre():
    y24, y25 = compute_years(
        [
            YearInput(2024, gains=-1_000, dividends=2_000),
            YearInput(2025, gains=300, dividends=400),
        ]
    )
    # 2024: las pérdidas compensan como mucho el 25 % de los dividendos (500).
    assert y24.cross_compensation == pytest.approx(500)
    assert y24.base == pytest.approx(1_500)
    assert [(c.year, c.amount) for c in y24.carry_out] == [(2024, pytest.approx(500))]
    # 2025: primero contra las ganancias (300) y luego el 25 % de los dividendos (100).
    assert y25.base == pytest.approx(300)
    assert y25.carry_used[0].amount == pytest.approx(400)
    assert y25.carry_out[0].amount == pytest.approx(100)


def test_las_perdidas_caducan_a_los_cuatro_anos():
    years = compute_years(
        [YearInput(2020, gains=-500, dividends=0), YearInput(2025, gains=1_000, dividends=0)]
    )
    assert years[1].carry_expired[0].amount == pytest.approx(500)
    assert years[1].base == pytest.approx(1_000)


def test_retenciones_y_doble_imposicion():
    (y,) = compute_years(
        [
            YearInput(
                2025,
                gains=0,
                dividends=1_000,
                withholding_es=95,
                withholding_foreign=75,
                foreign_income=500,
            )
        ]
    )
    assert y.tax == pytest.approx(190)
    # Lo pagado fuera (75) se recupera como mucho al 19 % de esa renta (95): entero.
    assert y.double_taxation == pytest.approx(75)
    assert y.to_pay == pytest.approx(190 - 75 - 95)
