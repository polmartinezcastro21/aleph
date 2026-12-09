import math
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.db import get_session
from app.main import app
from app.models import Instrument, InstrumentType, Price
from app.planning.models import BONDS, EMERGING, SP500, WORLD

START = date(2023, 1, 2)


@pytest.fixture
def client(session):
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def etfs(session):
    out = {}
    for n, (isin, drift) in enumerate(((WORLD, 0.08), (EMERGING, 0.04), (BONDS, 0.02),
                                       (SP500, 0.1))):  # fmt: skip
        inst = Instrument(type=InstrumentType.ETF, ticker=f"M{n}", name=isin, isin=isin,
                          data_source="t")  # fmt: skip
        session.add(inst)
        session.flush()
        for d in range(0, 1300, 1):
            day = START + timedelta(days=d)
            if day.weekday() < 5:
                price = 100 * math.exp(drift * d / 365 + 0.02 * math.sin(d / (7 + n)))
                session.add(Price(instrument_id=inst.id, date=day, close=round(price, 4)))
        out[isin] = inst
    session.flush()
    return out


def test_comparar_con_carteras_modelo(client, etfs):
    pid = client.post("/api/portfolios", json={"name": "Real", "kind": "real"}).json()["id"]
    for m in range(24):
        day = (START + timedelta(days=30 * m + 3)).isoformat()
        body = {"instrument_id": etfs[WORLD].id, "type": "buy", "date": day, "quantity": 1}
        assert client.post(f"/api/portfolios/{pid}/transactions", json=body).status_code == 201
    r = client.get(f"/api/portfolios/{pid}/models")
    assert r.status_code == 200, r.text
    data = r.json()
    models = {m["key"]: m for m in data["models"]}
    assert all(m["available"] for m in models.values())
    # Si tu cartera ES el modelo "todo a bolsa mundial", la diferencia es (casi) cero.
    assert models["world"]["difference"] == pytest.approx(0, abs=1.0)
    # Con bonos, menos altibajos.
    assert models["60_40"]["volatility"] < models["world"]["volatility"]
    assert len(data["dates"]) == len(data["portfolio"]) == len(models["60_40"]["history"])
