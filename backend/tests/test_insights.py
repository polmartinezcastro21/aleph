from types import SimpleNamespace as NS

import pytest

from app.analysis import insights
from app.analysis.insights import DISCOUNT_RATE, TERMINAL_GROWTH, dcf_equity


def company(id_=1, sector="Industrials", price=10.0, analysts=5, target=12.0, **metrics):
    base = {
        "market_cap": 1000.0, "pe": 10.0, "ev_to_ebitda": 8.0, "net_debt": 100.0,
        "free_cash_flow": 80.0, "revenue_cagr": 0.05, "revenue_growth": 0.06,
        "net_income_growth": 0.08, "roe": 0.18, "roic": 0.12, "net_margin": 0.1,
        "net_debt_to_ebitda": 1.0, "interest_coverage": 8.0, "current_ratio": 1.5,
        "debt_to_equity": 0.5, "fcf_to_net_income": 1.0, "fcf_yield": 0.08,
        "dividend_yield": 0.03, "earnings_yield": 0.1, "price_to_book": 1.5,
        "return_12m": 0.1, "share_dilution": 0.0,
    }  # fmt: skip
    base.update(metrics)
    return NS(
        instrument=NS(id=id_, name=f"Empresa {id_}"),
        profile=NS(sector=sector),
        snapshot=NS(
            price=price, target_mean=target, analyst_count=analysts, recommendation_mean=2.0
        ),  # fmt: skip
        metrics=base,
        valuation_vs_history={"pe": {"median": 12.0}},
        piotroski=NS(score=7),
        altman=NS(zone="segura"),
    )


def test_dcf_sin_crecimiento_es_una_perpetuidad():
    # Sin crecimiento extra, el valor se acerca a FCF·(1+g)/(r−g) del modelo de Gordon.
    v = dcf_equity(100, TERMINAL_GROWTH)
    assert v == pytest.approx(100 * (1 + TERMINAL_GROWTH) / (DISCOUNT_RATE - TERMINAL_GROWTH),
                              rel=0.01)  # fmt: skip
    assert dcf_equity(100, 0.10) > v


def test_valor_justo_con_varios_modelos():
    a = company()
    fv = insights.fair_value(a, {"pe": 15.0, "ev_to_ebitda": 10.0})
    keys = {m.key for m in fv.models}
    assert {"dcf", "pe_history", "pe_sector", "ev_sector", "analysts"} == keys
    pe_sector = next(m for m in fv.models if m.key == "pe_sector")
    assert pe_sector.value == pytest.approx(15.0)  # 10 € × 15 / 10
    assert fv.low <= fv.value <= fv.high
    assert fv.verdict == "infravalorada"


def test_bancos_sin_flujo_de_caja_ni_salud_de_industria():
    bank = company(sector="Financial Services")
    fv = insights.fair_value(bank, {"pe": 10.0})
    assert "dcf" not in {m.key for m in fv.models}
    result = insights.analyze(bank, {"pe": 10.0})
    health = {c.key: c.passed for c in result.items if c.axis == "health"}
    assert health["liquidity"] is None and health["altman"] is None


def test_nota_de_salud_y_frases():
    good = insights.analyze(company(), {"pe": 15.0, "ev_to_ebitda": 10.0})
    assert good.health >= 4 and good.health_label in ("Buena", "Excelente")
    assert good.strengths and all(s.endswith(".") for s in good.strengths)
    bad = insights.analyze(
        company(net_debt_to_ebitda=6.0, interest_coverage=1.0, current_ratio=0.6,
                debt_to_equity=3.0, roic=0.01, roe=0.01, revenue_growth=-0.1,
                net_income_growth=-0.3, revenue_cagr=-0.02, fcf_to_net_income=0.2),
        {"pe": 15.0},
    )  # fmt: skip
    assert bad.health <= 2
    assert "Está muy endeudada para lo que gana." in bad.weaknesses
    assert 0 <= bad.flake["health"]["score"] <= 2


def test_rivales_de_tamano_parecido():
    me = company(1, market_cap=1000.0)
    peers = [me] + [company(i, market_cap=mc) for i, mc in ((2, 50.0), (3, 900.0), (4, 5000.0))]
    closest = insights.closest_peers(me, peers, n=2)
    assert [p.instrument.id for p in closest] == [3, 4]
