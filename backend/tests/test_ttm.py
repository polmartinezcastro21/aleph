# ruff: noqa: E501 - datos de prueba más legibles en una línea
from datetime import date

import pytest

from app.analysis.financials import CONCEPTS, Financials
from app.analysis.ttm import ttm, ttm_metrics, year_over_year

Q = [date(2025, 9, 30), date(2025, 12, 31), date(2026, 3, 31), date(2026, 6, 30), date(2026, 9, 30)]


def trimestres(ni: list[float]) -> Financials:
    return Financials(
        {d: {"Net Income": v, "Total Revenue": v * 10} for d, v in zip(Q, ni, strict=True)},
        CONCEPTS,
    )


def test_ultimos_doce_meses_y_trimestre_frente_al_anterior():
    q = trimestres([10, 12, 11, 13, 15])
    total, last = ttm(q, "net_income")
    assert total == 12 + 11 + 13 + 15 and last == date(2026, 9, 30)
    assert year_over_year(q, "net_income") == pytest.approx(15 / 10 - 1)
    m = ttm_metrics(q, market_cap=510.0, today=date(2026, 12, 1))
    assert m["pe_ttm"] == pytest.approx(10.0)
    assert m["last_quarter_age"] == 62


def test_sin_cuatro_trimestres_seguidos_no_hay_dato():
    q = Financials(
        {Q[0]: {"Net Income": 1.0}, Q[2]: {"Net Income": 1.0}, Q[4]: {"Net Income": 1.0}}, CONCEPTS
    )
    assert ttm(q, "net_income") == (None, None)
