# ruff: noqa: E501 - datos de prueba más legibles en una línea
from datetime import date
from types import SimpleNamespace

from app.analysis import thesis
from app.analysis.financials import CONCEPTS, Financials


def empresa(fcf: list[float], shares: list[float], equity: float, altman_zone: str, beneish_zone: str,
            pe: float, analysts: int, ret12: float):  # fmt: skip
    years = [date(2022 + i, 12, 31) for i in range(len(fcf))]
    f = Financials({
        y: {"Free Cash Flow": fcf[i], "Ordinary Shares Number": shares[i], "Stockholders Equity": equity,
            "Total Revenue": 100.0, "Net Income": 5.0}
        for i, y in enumerate(years)
    }, CONCEPTS)  # fmt: skip
    return SimpleNamespace(
        financials=f,
        metrics={
            "fcf_to_net_income": fcf[-1] / 5.0,
            "net_debt_to_ebitda": 1.0,
            "interest_coverage": 8.0,
            "current_ratio": 1.5,
            "pe": pe,
            "return_12m": ret12,
        },  # fmt: skip
        altman=SimpleNamespace(
            score=1.0 if altman_zone.startswith("riesgo") else 4.0, zone=altman_zone
        ),
        beneish=SimpleNamespace(
            score=-1.0 if beneish_zone != "sin señales" else -2.5, zone=beneish_zone
        ),
        analysts={"analyst_count": analysts},
    )


def test_numeros_solidos():
    a = empresa([10, 12, 14], [100, 100, 100], 80, "segura", "sin señales", 18, 12, 0.05)
    v = thesis.verdict(thesis.questions(a, {"pe": 20}), 0.05)
    assert v.label == "Números sólidos" and v.bad == 0


def test_empresa_de_historia_sube_sin_numeros_que_la_respalden():
    a = empresa([-5, -8, -10], [100, 110, 130], 80, "segura", "sin señales", 90, 3, 0.4)
    qs = {q.key: q.status for q in thesis.questions(a, {"pe": 20})}
    assert qs["cash"] == "bad" and qs["dilution"] == "bad" and qs["price"] == "bad"
    assert thesis.verdict(thesis.questions(a, {"pe": 20}), 0.4).label == "Empresa de historia"


def test_senales_de_peligro_con_riesgo_de_quiebra_y_maquillaje():
    a = empresa(
        [-5, -8, -10],
        [100, 110, 130],
        -3,
        "riesgo (no concluyente)",
        "posible manipulación",
        90,
        1,
        0.3,
    )
    v = thesis.verdict(thesis.questions(a, {"pe": 20}), 0.3)
    assert v.label == "Señales de peligro"
