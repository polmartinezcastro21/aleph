# ruff: noqa: E501 - datos de prueba más legibles en una línea
from datetime import date

import pytest

from app.analysis.banks import bank_metrics, is_bank
from app.analysis.financials import CONCEPTS, Financials

Y24, Y25 = date(2024, 12, 31), date(2025, 12, 31)


def banco(con_gastos_completos: bool) -> Financials:
    year = {
        "Net Income Common Stockholders": 12.0, "Net Interest Income": 40.0, "Operating Revenue": 60.0,
        "Tangible Book Value": 80.0, "Total Assets": 1600.0, "Net Loan": 900.0,
        "Cash Dividends Paid": -3.0, "Repurchase Of Capital Stock": -2.0,
        "Selling General And Administration": 20.0, "Reconciled Depreciation": 4.0,
    }  # fmt: skip
    if con_gastos_completos:
        year["Operating Expense"] = 27.0
    prev = dict(year) | {"Net Interest Income": 36.0}
    return Financials({Y24: prev, Y25: year}, CONCEPTS)


def test_cifras_de_un_banco():
    m = bank_metrics(banco(con_gastos_completos=False), market_cap=100.0)
    assert m["rote"] == pytest.approx(0.15)  # 12 / 80
    assert m["net_interest_margin"] == pytest.approx(0.025)  # 40 / 1600
    assert m["cost_to_income"] == pytest.approx(0.4)  # (20 + 4) / 60
    assert m["tangible_equity_ratio"] == pytest.approx(0.05)
    assert m["price_to_tangible_book"] == pytest.approx(1.25)
    assert m["shareholder_yield"] == pytest.approx(0.05)  # (3 + 2) / 100
    assert m["nii_growth"] == pytest.approx(40 / 36 - 1)


def test_si_publica_los_gastos_completos_se_usan_esos():
    assert bank_metrics(banco(con_gastos_completos=True), 100.0)["cost_to_income"] == pytest.approx(
        0.45
    )


def test_que_es_un_banco():
    assert is_bank("Banks - Diversified") and is_bank("Banks - Regional")
    assert not is_bank("Insurance - Life") and not is_bank(None)
