from datetime import date

import pytest

from app.planning.simulate import Plan, monthly_returns, simulate


def test_sin_riesgo_coincide_con_la_formula_del_interes_compuesto():
    # Si la bolsa subiera siempre un 1 % al mes, todos los futuros serían iguales.
    plan = Plan(
        initial=1000, monthly=100, years=2, equity_share=1.0, costs=0.0, inflation=0.0, paths=50
    )
    r = simulate([0.01] * 60, plan)
    expected = 1000.0
    for _ in range(24):
        expected = (expected + 100) * 1.01
    assert r.percentiles[10][-1] == pytest.approx(expected)
    assert r.percentiles[90][-1] == pytest.approx(expected)
    assert r.contributed[-1] == pytest.approx(1000 + 24 * 100)
    assert r.prob_loss == 0


def test_las_comisiones_restan_y_la_inflacion_se_descuenta():
    base = Plan(initial=10_000, monthly=0, years=10, costs=0.0, inflation=0.0, paths=20)
    caro = Plan(initial=10_000, monthly=0, years=10, costs=0.015, inflation=0.0, paths=20)
    r1 = simulate([0.005] * 60, base)
    r2 = simulate([0.005] * 60, caro)
    assert r2.percentiles[50][-1] < r1.percentiles[50][-1]
    con_inflacion = simulate(
        [0.005] * 60, Plan(initial=10_000, monthly=0, years=10, costs=0.0, inflation=0.02, paths=20)
    )
    assert con_inflacion.percentiles_real[50][-1] == pytest.approx(
        r1.percentiles[50][-1] / 1.02**10, rel=1e-6
    )


def test_con_riesgo_hay_abanico_y_probabilidad_de_objetivo():
    hist = [0.04, -0.03, 0.02, -0.05, 0.06, 0.01] * 20  # meses buenos y malos
    plan = Plan(initial=0, monthly=200, years=15, inflation=0.0, goal=40_000, paths=500)
    r = simulate(hist, plan)
    p = r.percentiles
    assert p[10][-1] < p[50][-1] < p[90][-1]  # hay incertidumbre
    assert 0 <= r.prob_goal <= 1
    assert r.median_worst_drawdown < 0


def test_rentabilidades_mensuales():
    pts = [(date(2026, 1, 5), 100.0), (date(2026, 1, 30), 110.0), (date(2026, 2, 27), 99.0)]
    assert monthly_returns(pts) == pytest.approx([-0.1])
