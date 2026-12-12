from types import SimpleNamespace

import pytest

from app.analysis.estimates import estimate_metrics


def est(eps, eps30, eps90, up, down, analysts, growth=0.1, currency="EUR"):
    return SimpleNamespace(eps_avg=eps, eps_30d=eps30, eps_90d=eps90, up_30d=up, down_30d=down,
                           analysts=analysts, eps_growth=growth, revenue_growth=0.05,
                           currency=currency)  # fmt: skip


def test_revisiones_al_alza():
    m = estimate_metrics({"0y": est(2.2, 2.0, 2.0, 8, 2, 10), "+1y": est(2.5, 2.5, 2.4, 6, 0, 10)},
                         price=25.0, quote_currency="EUR")  # fmt: skip
    assert m["eps_revision_30d"] == pytest.approx((0.1 + 0.0) / 2)
    assert m["revision_breadth"] == pytest.approx((8 - 2 + 6 - 0) / 20)
    assert m["forward_pe"] == pytest.approx(10.0)
    assert m["eps_growth_next"] == pytest.approx(0.1)


def test_sin_previsiones_o_en_otra_moneda():
    assert all(v is None for v in estimate_metrics(None, 10.0, "EUR").values())
    m = estimate_metrics({"+1y": est(2.0, 2.0, 2.0, 0, 0, 5, currency="USD")}, 10.0, "EUR")
    assert m["forward_pe"] is None  # beneficio en dólares y precio en euros: no se mezclan
