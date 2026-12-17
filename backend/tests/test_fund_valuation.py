# ruff: noqa: E501 - datos de prueba más legibles en una línea
from datetime import date, timedelta

from app.funds import valuation
from app.funds.info import verdict
from app.funds.service import share_class
from app.models import CategoryValuation


def test_veredicto():
    assert verdict(14, 18)[0] == "barato"
    assert verdict(19, 18)[0] == "normal"
    assert verdict(22, 18)[0] == "caro"
    assert verdict(28, 18)[0] == "muy caro"
    assert verdict(None, 18) == (None, None)


def test_resumen_con_bono_e_historia():
    d0 = date(2025, 1, 1)
    hist = [(d0 + timedelta(days=i), 22.0, 0.015, "proxy:URTH") for i in range(300)]
    s = valuation.summary("global", hist, 3.0)
    assert s["verdict"] == "caro" and s["history_median"] == 22.0
    assert abs(s["premium"] - (1 / 22 - 0.03)) < 1e-9 and "compensa algo" in s["premium_sentence"]
    assert "," in s["sentence"]  # decimales con coma


def test_actualizar_descarta_datos_absurdos(session):
    fake = {"URTH": (19.5, 0.014), "VYMI": (5.9, 0.04), "EEM": (300.0, 0.02)}
    valuation.update(session, date(2026, 12, 17), fetch=lambda t: fake.get(t, (None, None)), progress=lambda _: None)
    rows = {r.category: r for r in session.query(CategoryValuation)}
    assert float(rows["global"].pe) == 19.5
    assert rows["global_dividend"].pe is None and float(rows["global_dividend"].dividend_yield) == 0.04
    assert rows["emerging"].pe is None


def test_clase_del_fondo_por_su_nombre():
    assert share_class("iShares Core MSCI World UCITS ETF USD (Acc)") == {"distributes": False, "hedged": False}
    assert share_class("Vanguard FTSE All-World UCITS ETF USD Distributing")["distributes"] is True
    assert share_class("Fidelity MSCI World Index EUR P Acc H")["hedged"] is True
