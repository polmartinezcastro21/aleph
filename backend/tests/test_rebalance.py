import pytest

from app.planning.rebalance import Holding, drift, plan_contribution


def by_id(moves):
    return {m.instrument_id: m for m in moves}


def test_aportacion_que_cubre_los_huecos_y_sobra():
    # Objetivo 70/30. Hoy: 600 y 400 (60/40). Se aportan 500 → total 1.500 → ideal 1.050/450.
    h = [Holding(1, 600, 0.7), Holding(2, 400, 0.3)]
    m = by_id(plan_contribution(h, 500))
    # Huecos: 450 y 50 → suman 500, justo lo aportado.
    assert m[1].amount == pytest.approx(450) and m[2].amount == pytest.approx(50)
    assert m[1].weight_after == pytest.approx(0.7)


def test_aportacion_pequena_se_reparte_segun_lo_que_falta():
    h = [Holding(1, 600, 0.7), Holding(2, 400, 0.3)]
    m = by_id(plan_contribution(h, 100))
    # Total 1.100 → ideal 770/330: solo al 1 le falta (170). Todo va al 1.
    assert m[1].amount == pytest.approx(100) and m[2].amount == pytest.approx(0)


def test_nunca_vende_si_no_se_permite():
    h = [Holding(1, 900, 0.5), Holding(2, 100, 0.5)]
    m = plan_contribution(h, 200)
    assert all(x.amount >= 0 for x in m)
    assert sum(x.amount for x in m) == pytest.approx(200)


def test_rebalanceo_completo_con_ventas():
    h = [Holding(1, 900, 0.5), Holding(2, 100, 0.5)]
    m = by_id(plan_contribution(h, 0, allow_sells=True))
    assert m[1].amount == pytest.approx(-400) and m[2].amount == pytest.approx(400)


def test_cartera_vacia():
    m = by_id(plan_contribution([Holding(1, 0, 0.8), Holding(2, 0, 0.2)], 1000))
    assert m[1].amount == pytest.approx(800) and m[2].amount == pytest.approx(200)


def test_el_objetivo_debe_sumar_100():
    with pytest.raises(ValueError):
        plan_contribution([Holding(1, 100, 0.5), Holding(2, 100, 0.3)], 100)


def test_desviacion():
    d = drift([Holding(1, 800, 0.7), Holding(2, 200, 0.3)])
    assert d[1] == pytest.approx(0.1) and d[2] == pytest.approx(-0.1)
