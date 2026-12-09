from datetime import date, timedelta

import pytest

from app.analysis.financials import Financials
from app.lab.experiments import Prices
from app.lab.scores_backtest import Company, backtest, financials_as_of, spearman


def test_spearman():
    assert spearman(list(range(20)), [x * 3 for x in range(20)]) == pytest.approx(1)
    assert spearman(list(range(20)), [-x for x in range(20)]) == pytest.approx(-1)
    assert spearman([1.0, 2.0], [1.0, 2.0]) is None  # muy pocos datos


def test_no_se_usan_cuentas_que_aun_no_se_habian_publicado():
    f = Financials(
        {date(2023, 12, 31): {"Net Income": 1.0}, date(2024, 12, 31): {"Net Income": 2.0}}
    )
    # El 1 de marzo de 2025 las cuentas de 2024 aún no estaban publicadas.
    assert financials_as_of(f, date(2025, 3, 1)).years == [date(2023, 12, 31)]
    assert financials_as_of(f, date(2025, 4, 30)).years == [date(2024, 12, 31), date(2023, 12, 31)]


def test_si_el_momento_predice_el_futuro_el_ic_lo_detecta():
    # 40 empresas que suben cada una a su ritmo, siempre igual: las que más subieron en el
    # pasado son las que más suben después. El factor "momento" debería tener IC ≈ 1.
    start = date(2018, 1, 1)
    companies = {}
    for k in range(40):
        g = -0.2 + 0.015 * k  # de -20 % a +38 % al año
        pts = [
            (start + timedelta(days=i), 100 * (1 + g) ** (i / 365))
            for i in range(365 * 7)
            if (start + timedelta(days=i)).weekday() < 5
        ]
        f = Financials(
            {
                date(y, 12, 31): {
                    "Net Income": 10.0,
                    "Total Revenue": 100.0,
                    "Ordinary Shares Number": 10.0,
                }
                for y in range(2018, 2025)
            }
        )
        companies[k] = Company(f, "Industrials", Prices(pts))
    r = backtest(
        companies, [date(2021, 4, 30), date(2022, 4, 30), date(2023, 4, 30)], today=date(2025, 1, 1)
    )
    assert len(r["periods"]) == 3
    assert r["summary"]["momentum"]["mean_ic"] == pytest.approx(1, abs=0.01)
    assert r["avg_quantile_return"][5] > r["avg_quantile_return"][1]
