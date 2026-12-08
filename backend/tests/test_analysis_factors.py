import pytest

from app.analysis.factors import factor_scores, percentiles


def test_percentiles_y_sentido():
    values = {1: 10.0, 2: 20.0, 3: 30.0, 4: 40.0, 5: 50.0, 6: None}
    assert percentiles(values, 1) == {1: 0, 2: 25, 3: 50, 4: 75, 5: 100}
    # Si "menos es mejor", el orden se invierte.
    assert percentiles(values, -1)[1] == 100


def test_empates_y_pocos_datos():
    assert percentiles({1: 5.0, 2: 5.0, 3: 1.0, 4: 9.0, 5: 7.0}, 1)[1] == pytest.approx(37.5)
    assert percentiles({1: 1.0, 2: 2.0}, 1) == {}  # menos de 5 empresas: no es fiable


def test_factores_con_datos_incompletos():
    rows = {
        i: {
            "roe": float(i),
            "roic": float(i),
            "operating_margin": None,
            "fcf_to_net_income": None,
            "piotroski": None,
        }
        for i in range(1, 7)
    }
    scores = factor_scores(rows)
    # Calidad tiene 5 métricas y solo hay 2: no llega a la mitad → sin puntuación.
    assert scores[6]["quality"].score is None
    rows = {k: r | {"piotroski": float(k)} for k, r in rows.items()}
    scores = factor_scores(rows)
    assert scores[6]["quality"].score == 100
    assert scores[1]["quality"].score == 0
