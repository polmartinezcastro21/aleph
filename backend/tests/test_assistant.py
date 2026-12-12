import pytest
from fastapi.testclient import TestClient

from app.api.assistant import get_client
from app.assistant import service
from app.db import get_session
from app.main import app


class FakeLLM:
    """Primero pide una herramienta y después responde con lo que le han dado."""

    def __init__(self):
        self.calls = []

    def available(self):
        return True

    def chat(self, messages, tools=None):
        self.calls.append(messages)
        if not any(m.get("role") == "tool" for m in messages):
            return {"role": "assistant", "content": "", "tool_calls": [
                {"function": {"name": "objetivo_ahorro",
                              "arguments": {"cantidad": 12000, "fecha": "2030-01-01"}}}
            ]}  # fmt: skip
        tool_msg = next(m for m in messages if m.get("role") == "tool")
        return {"role": "assistant", "content": f"Resultado: {tool_msg['content'][:40]}"}


@pytest.fixture
def client(session):
    fake = FakeLLM()
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_client] = lambda: fake
    yield TestClient(app), fake
    app.dependency_overrides.clear()


def test_el_asistente_usa_herramientas(client):
    c, fake = client
    r = c.post(
        "/api/assistant/chat",
        json={"messages": [{"role": "user", "content": "¿Cuánto al mes para 12.000 € en 2030?"}]},
    )  # noqa: E501
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["tools_used"] == ["objetivo_ahorro"]
    assert body["answer"].startswith("Resultado:")
    assert fake.calls[0][0]["role"] == "system"


def test_herramienta_desconocida_o_mal_llamada(session):
    from app.models import User

    user = User(name="X")
    session.add(user)
    session.flush()
    assert "error" in service.run_tool(session, user, "borrar_todo", {})
    assert "error" in service.run_tool(session, user, "objetivo_ahorro", {"cantidad": 1})
