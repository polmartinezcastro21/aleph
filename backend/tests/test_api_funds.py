from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.db import get_session
from app.main import app
from app.models import FundProfile, Instrument, InstrumentType, Price

HOY = date.today()


@pytest.fixture
def client(session):
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


def crear(session, ticker, tipo, crecimiento, benchmark_id=None):
    inst = Instrument(type=tipo, ticker=ticker, name=f"Fondo {ticker}", data_source="t")
    session.add(inst)
    session.flush()
    for i in range(3 * 365, -1, -1):
        d = HOY - timedelta(days=i)
        if d.weekday() < 5:
            t = (3 * 365 - i) / 365.25
            session.add(Price(instrument_id=inst.id, date=d, close=100 * (1 + crecimiento) ** t))
    session.add(FundProfile(instrument_id=inst.id, category="global", benchmark_id=benchmark_id))
    session.flush()
    return inst


def test_listado_detalle_y_comision_manual(client, session):
    etf = crear(session, "ETF.T", InstrumentType.ETF, 0.08)
    fondo = crear(session, "FON.T", InstrumentType.FUND, 0.077, benchmark_id=etf.id)

    rows = {r["id"]: r for r in client.get("/api/funds").json()}
    m = rows[fondo.id]["metrics"]
    assert m["return_1y"] == pytest.approx(0.077, abs=0.002)
    assert m["tracking_difference"] == pytest.approx(-0.003, abs=0.001)
    assert rows[fondo.id]["benchmark_name"] == "Fondo ETF.T"

    r = client.put(
        f"/api/funds/{fondo.id}/expense-ratio",
        json={"value": 0.12, "source": "KID de noviembre de 2026"},
    )
    assert r.status_code == 200
    detail = client.get(f"/api/funds/{fondo.id}").json()
    assert detail["expense_ratio"] == pytest.approx(0.12)
    assert detail["expense_ratio_source"] == "KID de noviembre de 2026"
    assert detail["chart"]["fund"][0]["value"] == pytest.approx(100)


def test_comparar_fondos(client, session):
    a = crear(session, "A.T", InstrumentType.ETF, 0.08)
    b = crear(session, "B.T", InstrumentType.FUND, 0.05)
    data = client.get("/api/funds/compare", params={"ids": f"{a.id},{b.id}"}).json()
    assert set(data["series"]) == {str(a.id), str(b.id)}
    assert data["correlation"][f"{a.id}-{a.id}"] == pytest.approx(1)


def test_comision_no_valida(client, session):
    f = crear(session, "C.T", InstrumentType.FUND, 0.05)
    r = client.put(f"/api/funds/{f.id}/expense-ratio", json={"value": 9, "source": "x"})
    assert r.status_code == 422
    assert client.get("/api/funds/999999").status_code == 404
