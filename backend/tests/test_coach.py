# ruff: noqa: E501 - datos de prueba más legibles en una línea
from datetime import date, timedelta

from app import fund_portfolios as fp
from app.alerts import rules


def test_rebalanceo():
    assert rules.rebalance_drift(1, "Mi cartera", 0.03, "Fondo A", date(2026, 12, 17)) == []
    d = rules.rebalance_drift(1, "Mi cartera", 0.08, "Fondo A", date(2026, 12, 17))
    assert d[0].key == "rebalanceo:1:2026-12" and "8 puntos" in d[0].detail


def test_aportacion_solo_a_principio_de_mes():
    assert rules.monthly_contribution(1, "X", date(2026, 12, 3))[0].key == "aportacion:1:2026-12"
    assert rules.monthly_contribution(1, "X", date(2026, 12, 17)) == []


def test_calma_en_las_caidas():
    assert rules.market_drop(-0.05, date(2026, 10, 1)) == []
    d = rules.market_drop(-0.22, date(2026, 10, 1))
    assert d[0].key == "calma:20:2026-10-01" and d[0].severity == "aviso" and "22 %" in d[0].title


def test_estadisticas_de_una_serie():
    start = date(2020, 1, 1)
    series = [(start + timedelta(days=i), v) for i, v in enumerate([100.0] * 200 + [70.0] * 200 + [140.0] * 400)]
    s = fp.stats(series)
    assert round(s["max_drawdown"], 2) == -0.30 and round(s["total"], 2) == 0.40 and s["worst_12m"] < 0


def test_carteras_coherentes():
    for p in fp.PORTFOLIOS:
        assert sum(p.weights.values()) == 100
    assert [p.equity for p in fp.PORTFOLIOS][:4] == [100, 80, 60, 40]
