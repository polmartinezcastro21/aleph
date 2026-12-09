from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.db import get_session
from app.main import app
from app.models import Instrument, InstrumentType, Price, UniverseMember


@pytest.fixture
def client(session):
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


def fondo(session, ticker, precio=10.0):
    inst = Instrument(
        type=InstrumentType.FUND, ticker=ticker, name=f"Fondo {ticker}", data_source="t"
    )
    session.add(inst)
    session.flush()
    session.add(Price(instrument_id=inst.id, date=date.today() - timedelta(days=1), close=precio))
    session.flush()
    return inst


def test_reparto_objetivo_y_aportacion(client, session):
    a, b = fondo(session, "A.T"), fondo(session, "B.T")
    pid = client.post("/api/portfolios", json={"name": "Plan", "kind": "practice"}).json()["id"]
    ayer = (date.today() - timedelta(days=1)).isoformat()
    for inst, qty in ((a, 60), (b, 40)):  # 600 € y 400 €
        r = client.post(
            f"/api/portfolios/{pid}/transactions",
            json={
                "instrument_id": inst.id,
                "type": "buy",
                "date": ayer,
                "quantity": qty,
                "price": 10,
            },
        )
        assert r.status_code == 201

    # Sin objetivo no se puede calcular la aportación.
    assert (
        client.post(f"/api/portfolios/{pid}/contribution", json={"amount": 500}).status_code == 422
    )

    plan = client.put(
        f"/api/portfolios/{pid}/targets",
        json=[{"instrument_id": a.id, "percent": 70}, {"instrument_id": b.id, "percent": 30}],
    ).json()
    assert plan["target_sum"] == pytest.approx(1)
    row_a = next(r for r in plan["rows"] if r["instrument_id"] == a.id)
    assert row_a["weight"] == pytest.approx(0.6) and row_a["drift"] == pytest.approx(-0.1)

    moves = client.post(f"/api/portfolios/{pid}/contribution", json={"amount": 500}).json()["moves"]
    by_id = {m["instrument_id"]: m["amount"] for m in moves}
    assert by_id[a.id] == pytest.approx(450) and by_id[b.id] == pytest.approx(50)


def test_objetivo_que_pasa_del_100(client, session):
    a = fondo(session, "C.T")
    pid = client.post("/api/portfolios", json={"name": "Mal", "kind": "practice"}).json()["id"]
    r = client.put(
        f"/api/portfolios/{pid}/targets",
        json=[{"instrument_id": a.id, "percent": 100}, {"instrument_id": a.id, "percent": 10}],
    )
    assert r.status_code == 422


def test_simulador(client, session):
    idx = Instrument(type=InstrumentType.INDEX, ticker="^T", name="Índice", data_source="t")
    session.add(idx)
    session.flush()
    session.add(UniverseMember(universe="lab", instrument_id=idx.id))
    p = 100.0
    for m in range(120):  # 10 años de precios mensuales que suben un 0,5 % al mes
        session.add(Price(instrument_id=idx.id, date=date(2010 + m // 12, m % 12 + 1, 15), close=p))
        p *= 1.005
    session.flush()
    r = client.post(
        "/api/planning/simulate",
        json={
            "index_id": idx.id,
            "monthly": 100,
            "years": 5,
            "inflation": 0,
            "costs": 0,
            "goal": 1000,
        },
    ).json()
    assert len(r["years"]) == 5 and r["contributed"][-1] == pytest.approx(6000)
    assert r["percentiles"]["50"][-1] > 6000  # sube siempre: acaba con más de lo aportado
    assert r["prob_goal"] == 1 and r["prob_loss"] == 0
