from datetime import date, timedelta

import pytest

from app.rankings import price_stats

TODAY = date(2026, 12, 1)


def serie(growth_per_year: float, years: int = 6):
    days = years * 365
    return [
        (TODAY - timedelta(days=days - i), 100 * (1 + growth_per_year) ** (i / 365))
        for i in range(0, days + 1, 1)
    ]


def test_cifras_del_precio_iguales_para_cualquier_inversion():
    s = price_stats(serie(0.08), rf3=0.02, today=TODAY)
    assert s["return_3y"] == pytest.approx(0.08, abs=0.005)
    assert s["return_5y"] == pytest.approx(0.08, abs=0.005)
    assert s["max_drawdown_5y"] == pytest.approx(0.0, abs=1e-9)


def test_rentabilidades_imposibles_se_descartan():
    s = price_stats(serie(1.5), rf3=0.0, today=TODAY)  # +150 % al año durante años
    assert s["return_3y"] is None and s["return_5y"] is None
    assert s["return_1y"] is not None  # en un solo año sí puede pasar
