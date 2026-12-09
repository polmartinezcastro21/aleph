from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.db import get_session
from app.demo import seed
from app.main import app


@pytest.fixture
def client(session):
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.mark.real_auth
def test_demo_con_datos_y_entrada_sin_contrasena(client, session, monkeypatch):
    seed(session, today=date(2026, 12, 1))
    assert client.post("/api/auth/demo").status_code == 404  # fuera del modo demo no existe

    monkeypatch.setattr(settings, "demo_mode", True)
    status = client.get("/api/auth/status").json()
    assert status["demo_mode"] and not status["setup_required"]
    assert client.post("/api/auth/setup", json={}).status_code in (409, 422)

    r = client.post("/api/auth/demo")
    assert r.status_code == 200 and r.json()["email"] == "demo@cartera.local"

    portfolios = client.get("/api/portfolios").json()
    assert {p["name"] for p in portfolios} == {"Mi cartera", "Práctica"}
    report = client.get("/api/tax/report").json()
    (acme,) = [d for d in report["disposals"] if d["instrument"]["ticker"] == "DEMO-ACME"]
    assert acme["gain"] < 0 and acme["blocked_loss"] < 0  # la regla de los dos meses
    assert len(report["transfers"]) == 1
    summary = client.get("/api/expenses/summary", params={"month": "2026-11"}).json()
    assert summary["current"]["income"] == pytest.approx(1650)
    assert summary["savings_capacity"] > 0

    # Volver a crearla no duplica nada.
    seed(session, today=date(2026, 12, 1))
