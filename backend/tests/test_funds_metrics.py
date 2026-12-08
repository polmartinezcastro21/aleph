import math
from datetime import date, timedelta

import pytest

from app.funds.metrics import (
    annualized_return,
    calendar_year_returns,
    correlation_matrix,
    cost_impact,
    max_drawdown,
    sharpe,
    tracking,
    volatility,
)

HOY = date(2026, 12, 4)  # viernes


def serie(dias: int, crecimiento_anual: float, ruido: float = 0.0, desfase: int = 0):
    """Precios diarios (días hábiles) que crecen a un ritmo anual dado."""
    out = []
    for i in range(dias, -1, -1):
        d = HOY - timedelta(days=i)
        if d.weekday() >= 5:
            continue
        t = (d - (HOY - timedelta(days=dias))).days / 365.25
        wobble = ruido * math.sin((i + desfase) / 3)
        out.append((d, 100 * (1 + crecimiento_anual) ** t * (1 + wobble)))
    return out


def test_rentabilidad_anualizada():
    s = serie(5 * 366, 0.08)
    assert annualized_return(s, 3, HOY) == pytest.approx(0.08, abs=0.002)
    assert annualized_return(s, 10, HOY) is None  # no hay 10 años de historia


def test_rentabilidad_por_años_naturales():
    s = [(date(2023, 12, 29), 100.0), (date(2024, 12, 31), 110.0), (date(2025, 12, 31), 99.0)]
    r = calendar_year_returns(s)
    assert r[2024] == pytest.approx(0.10)
    assert r[2025] == pytest.approx(-0.10)
    assert 2023 not in r  # no hay precio de cierre de 2022


def test_caida_maxima_y_recuperacion():
    s = [(date(2024, 1, d), p) for d, p in [(1, 100), (2, 120), (3, 90), (4, 110), (5, 121)]]
    dd = max_drawdown(s)
    assert dd.depth == pytest.approx(-0.25)
    assert dd.peak == date(2024, 1, 2) and dd.trough == date(2024, 1, 3)
    assert dd.recovered == date(2024, 1, 5)


def test_volatilidad_y_sharpe():
    tranquilo = serie(4 * 366, 0.07, ruido=0.002)
    movido = serie(4 * 366, 0.07, ruido=0.03)
    assert volatility(tranquilo, 3, HOY) < volatility(movido, 3, HOY)
    assert sharpe(0.07, 0.15, 0.02) == pytest.approx(1 / 3)


def test_coste_real_frente_al_indice():
    indice = serie(4 * 366, 0.08, ruido=0.01)
    # El fondo es el índice menos un 0,3 % al año de costes.
    fondo = [(d, p * (1 - 0.003) ** ((d - indice[0][0]).days / 365.25)) for d, p in indice]
    t = tracking(fondo, indice, 3, HOY)
    assert t.difference == pytest.approx(-0.003, abs=0.0005)
    assert t.error < 0.002
    assert t.correlation > 0.99


def test_sin_historia_en_comun_no_hay_tracking():
    assert tracking(serie(200, 0.05), serie(200, 0.05), 3, HOY) is None


def test_correlaciones():
    a = serie(3 * 366, 0.07, ruido=0.02)
    b = serie(3 * 366, 0.05, ruido=0.02)  # se mueve igual que a
    c = serie(3 * 366, 0.05, ruido=0.02, desfase=5)  # se mueve distinto
    m = correlation_matrix({1: a, 2: b, 3: c}, 3, HOY)
    assert m[(1, 1)] == pytest.approx(1)
    assert m[(1, 2)] > 0.95
    assert m[(1, 3)] < m[(1, 2)]


def test_impacto_de_la_comision():
    barato = cost_impact(10_000, 30, 0.07, 0.001)
    caro = cost_impact(10_000, 30, 0.07, 0.015)
    assert barato == pytest.approx(10_000 * 1.069**30)
    # Un 1,4 % al año de diferencia, en 30 años: 74.017 € frente a 49.840 € (unos 24.000 €).
    assert barato - caro == pytest.approx(10_000 * (1.069**30 - 1.055**30))
    assert barato - caro > 24_000
