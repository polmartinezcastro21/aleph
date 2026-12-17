# ruff: noqa: E501 - datos de prueba más legibles en una línea
from app.funds.explain import explain, facts


class FakeLLM:
    def __init__(self):
        self.messages = None

    def chat(self, messages, tools=None):
        self.messages = messages
        return {"content": " Explicación "}


FUND = {"name": "Fondo A", "isin": "IE1", "category": "global", "category_label": "Mundo", "index_name": "MSCI World",
        "is_etf": False, "distributes": False, "hedged": False, "expense_ratio": 0.12,
        "metrics": {"return_1y": 0.1, "return_5y": 0.08, "max_drawdown": -0.34, "volatility_3y": 0.15}}  # fmt: skip


def test_datos_que_se_pasan_a_la_ia():
    text = facts(FUND, {"pe": 19.6, "verdict": "normal", "ref_pe": 18})
    assert "traspasable" in text and "0,12 %" in text and "10,0 %" in text and "PER 19,6" in text


def test_explicacion():
    llm = FakeLLM()
    out = explain([FUND, FUND | {"name": "ETF B", "is_etf": True}], {}, {("Fondo A", "ETF B"): 0.99}, llm)
    assert out == "Explicación"
    assert "No recomiendes" in llm.messages[0]["content"]
    assert "ETF B" in llm.messages[1]["content"] and "0.99" in llm.messages[1]["content"]
