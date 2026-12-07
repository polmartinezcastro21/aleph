import pytest
from fastapi.testclient import TestClient

from app.api.instruments import get_provider
from app.db import get_session
from app.main import app
from tests.fakes import FakeProvider


@pytest.fixture
def client(session):
    provider = FakeProvider()
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_provider] = lambda: provider
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_alta_y_consulta_de_precios(client):
    r = client.post("/api/instruments", json={"query": "IE00B03HD191"})
    assert r.status_code == 201
    inst = r.json()
    assert inst["name"] == "Fondo Global"
    assert inst["price_count"] == 10
    assert inst["last_close"] == "109.000000"

    r = client.get(f"/api/instruments/{inst['id']}/prices", params={"start": "2026-11-10"})
    assert [p["date"] for p in r.json()] == ["2026-11-10", "2026-11-11"]

    assert any(i["id"] == inst["id"] for i in client.get("/api/instruments").json())


def test_errores_de_alta(client):
    assert client.post("/api/instruments", json={"query": "NOEXISTE"}).status_code == 404
    client.post("/api/instruments", json={"query": "AMP.MC"})
    assert client.post("/api/instruments", json={"query": "AMP.MC"}).status_code == 409


def test_precios_de_instrumento_inexistente(client):
    assert client.get("/api/instruments/999999/prices").status_code == 404
