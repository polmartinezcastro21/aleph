from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.db import get_session
from app.main import app
from app.planning.goals import future_value, goal_status, required_monthly


def test_interes_compuesto():
    assert future_value(1000, 0, 12, 0.0) == pytest.approx(1000)
    assert future_value(1000, 0, 12, 0.05) == pytest.approx(1050)
    assert future_value(0, 100, 12, 0.0) == pytest.approx(1200)
    # La aportación necesaria lleva exactamente al objetivo.
    p = required_monthly(5000, 20000, 48, 0.05)
    assert future_value(5000, p, 48, 0.05) == pytest.approx(20000)
    assert required_monthly(30000, 20000, 48, 0.05) == 0


def test_estado_del_objetivo():
    st = goal_status(20000, date(2030, 12, 1), 5000, 300, date(2026, 12, 1))
    assert st.months_left == 48
    assert st.progress == pytest.approx(0.25)
    assert st.projected_bad < st.projected < st.projected_good
    assert st.on_track == (st.projected >= 20000)
    assert not st.reached


@pytest.fixture
def client(session):
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_api_de_objetivos(client):
    body = {"name": "Entrada del piso", "target_amount": 20000, "target_date": "2030-12-01",
            "monthly_plan": 300}  # fmt: skip
    r = client.post("/api/goals", json=body)
    assert r.status_code == 201, r.text
    g = r.json()
    assert g["pace_source"] == "plan" and g["required_monthly"] > 300
    assert client.get("/api/goals").json()[0]["name"] == "Entrada del piso"
    pasado = body | {"target_date": "2020-01-01"}
    assert client.post("/api/goals", json=pasado).status_code == 422
    assert client.delete(f"/api/goals/{g['id']}").status_code == 204
