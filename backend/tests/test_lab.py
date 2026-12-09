from datetime import date, timedelta

import pytest

from app.lab.experiments import (
    after_drawdown,
    drawdown_episodes,
    holding_periods,
    lump_vs_dca,
    momentum_backtest,
    seasonality,
)
from app.lab.stats import bootstrap_ci, random_baseline_pvalue, summarize, t_stat


def diaria(inicio: date, dias: int, f):
    """Serie diaria (días hábiles) con precio f(i)."""
    out = []
    for i in range(dias):
        d = inicio + timedelta(days=i)
        if d.weekday() < 5:
            out.append((d, f(i)))
    return out


def test_resumen_y_estadistica():
    s = summarize([0.1, -0.05, 0.2, 0.0, 0.05])
    assert s["n"] == 5 and s["median"] == 0.05 and s["pct_positive"] == 0.6
    assert t_stat([0.01] * 3 + [0.011] * 3) > 10  # siempre positivo y estable: muy significativo
    lo, hi = bootstrap_ci([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
    assert lo < 3.5 < hi
    # Si la "señal" es igual que elegir al azar, el p-valor es alto.
    assert random_baseline_pvalue(0.0, [-1.0, 0.0, 1.0] * 50, 10) > 0.3


def test_episodios_de_caida():
    # Sube a 100, cae a 70 (-30 %), sigue a 60, recupera 100, cae a 75 (-25 %).
    precios = [80, 100, 85, 79, 70, 60, 90, 100, 110, 82, 75, 90]
    pts = [(date(2020, 1, 1) + timedelta(days=i), float(p)) for i, p in enumerate(precios)]
    eps = drawdown_episodes(pts, -0.2)
    assert len(eps) == 2  # la primera crisis cuenta una sola vez
    assert eps[0]["price"] == 79  # primer día por debajo de -20 %
    assert eps[0]["bottom"] == 60 and eps[0]["recovered"] == pts[7][0]
    assert eps[1]["recovered"] is None  # la segunda aún no se ha recuperado


def test_despues_de_una_caida():
    # 10 años subiendo un 10 % anual con una caída del 30 % en medio.
    inicio = date(2010, 1, 1)

    def f(i):
        base = 100 * 1.1 ** (i / 365)
        return base * 0.7 if 1500 <= i < 1600 else base

    r = after_drawdown(diaria(inicio, 3650, f), -0.25, horizons=(1,))
    assert len(r["episodes"]) == 1
    h = r["horizons"][1]
    assert h["after_drop"]["n"] == 1
    assert h["after_drop"]["median"] > h["any_day"]["median"]  # comprar en la caída fue mejor


def test_cuanto_aguantar():
    pts = diaria(date(2000, 1, 1), 365 * 12, lambda i: 100 * 1.05 ** (i / 365))
    r = holding_periods(pts, horizons=(1, 10))
    assert r[1]["median"] == pytest.approx(0.05, abs=0.005)
    assert r[10]["pct_positive"] == 1.0
    assert 20 not in holding_periods(pts, horizons=(20,))  # no hay 20 años de datos


def test_todo_de_golpe_en_un_mercado_que_sube():
    pts = diaria(date(2000, 1, 1), 365 * 13, lambda i: 100 * 1.08 ** (i / 365))
    r = lump_vs_dca(pts, spread_months=12, horizon_years=10)
    assert r["cases"] > 0
    assert r["lump_wins"] == 1.0  # si siempre sube, invertir antes siempre gana


def test_estacionalidad():
    # Mercado que sube un 2 % en enero y está plano el resto: enero destaca.
    pts, p = [], 100.0
    d = date(2000, 1, 1)
    while d < date(2020, 1, 1):
        if d.weekday() < 5:
            if d.month == 1:
                p *= 1.02 ** (1 / 21)
            pts.append((d, p))
        d += timedelta(days=1)
    r = seasonality(pts)
    enero = r["months"][0]
    assert enero["name"] == "enero" and enero["mean"] == pytest.approx(0.02, abs=0.003)
    assert r["months"][5]["mean"] == pytest.approx(0, abs=1e-9)  # junio plano
    assert r["sell_in_may"]["winter_better"] == 1.0


def test_momento():
    # 30 acciones: las que más suben siguen subiendo (momento perfecto).
    stocks = {}
    for k in range(30):
        growth = 0.002 * k  # cada acción con su ritmo fijo
        stocks[k] = diaria(date(2015, 1, 1), 365 * 4, lambda i, g=growth: 100 * (1 + g) ** (i / 30))
    r = momentum_backtest(stocks, min_stocks=20)
    assert r["months"] > 20
    assert r["annual_top"] > r["annual_all"] > r["annual_bottom"]
    assert r["top_beats_bottom"] == 1.0


def test_momento_con_costes():
    stocks = {}
    for k in range(30):
        growth = 0.002 * k
        stocks[k] = diaria(date(2015, 1, 1), 365 * 4, lambda i, g=growth: 100 * (1 + g) ** (i / 30))
    sin = momentum_backtest(stocks, min_stocks=20)
    con = momentum_backtest(stocks, min_stocks=20, cost=0.01)
    # Siempre son las mismas acciones: solo se paga la primera compra.
    assert con["avg_turnover"] < 0.1
    assert con["annual_top"] < sin["annual_top"]
    assert con["annual_top"] == pytest.approx(sin["annual_top"], abs=0.03)
