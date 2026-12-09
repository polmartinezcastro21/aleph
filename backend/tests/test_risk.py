import math
import random
from datetime import date, timedelta

import pytest

from app.risk import explain, portfolio_risk, risk_class, risk_word

TODAY = date(2026, 12, 1)


def walk(seed: int, weekly_vol: float, weeks: int = 160) -> list[tuple[date, float]]:
    rng = random.Random(seed)
    price, out = 100.0, []
    for w in range(weeks):
        d = TODAY - timedelta(weeks=weeks - w)
        price *= math.exp(rng.gauss(0, weekly_vol))
        out.append((d, price))
    return out


def test_niveles_de_riesgo_como_en_el_folleto():
    assert risk_class(0.003) == 1
    assert risk_class(0.04) == 2  # bonos
    assert risk_class(0.15) == 4  # indexado mundial
    assert risk_class(0.25) == 5
    assert risk_class(0.45) == 6  # acción pequeña
    assert risk_class(0.9) == 7
    assert risk_class(None) is None
    assert risk_word(0.15) == "media"


def test_explicacion_en_palabras():
    v = explain(0.15)
    assert v.typical_low == pytest.approx(-0.09) and v.typical_high == pytest.approx(0.21)
    assert "−" not in v.sentence and "%" in v.sentence
    assert explain(None) is None


def test_combinar_inversiones_reduce_el_riesgo():
    a, b = walk(1, 0.02), walk(2, 0.02)  # independientes, misma volatilidad
    alone = portfolio_risk({1: 1.0}, {1: a}, TODAY)
    mixed = portfolio_risk({1: 0.5, 2: 0.5}, {1: a, 2: b}, TODAY)
    assert mixed.volatility < alone.volatility
    assert mixed.diversification > 0.15
    assert sum(mixed.contributions.values()) == pytest.approx(1)


def test_lo_mismo_dos_veces_no_diversifica():
    a = walk(3, 0.02)
    r = portfolio_risk({1: 0.5, 2: 0.5}, {1: a, 2: a}, TODAY)
    assert r.diversification == pytest.approx(0, abs=1e-9)


def test_sin_historia_suficiente():
    short = walk(4, 0.02, weeks=10)
    assert portfolio_risk({1: 1.0}, {1: short}, TODAY) is None
