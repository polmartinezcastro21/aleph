from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.db import get_session
from app.main import app
from app.models import Instrument, InstrumentType, Price, User

D1 = date(2026, 1, 5)


@pytest.fixture
def client(session):
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def fondo(session):
    inst = Instrument(type=InstrumentType.FUND, ticker="TEST.F", name="Fondo Test", data_source="t")
    session.add(inst)
    session.flush()
    # 100, 101, 102... durante 30 días
    for i in range(30):
        session.add(Price(instrument_id=inst.id, date=D1 + timedelta(days=i), close=100 + i))
    session.flush()
    return inst


def crear_cartera(client, name="Práctica", kind="practice"):
    r = client.post("/api/portfolios", json={"name": name, "kind": kind})
    assert r.status_code == 201
    return r.json()["id"]


def comprar(client, pid, inst_id, day, qty, price=None, type_="buy"):
    body = {"instrument_id": inst_id, "type": type_, "date": day.isoformat(), "quantity": qty}
    if price is not None:
        body["price"] = price
    return client.post(f"/api/portfolios/{pid}/transactions", json=body)


def test_flujo_completo_de_una_cartera(client, fondo):
    pid = crear_cartera(client)
    # Sin precio: usa el publicado ese día (100)
    r = comprar(client, pid, fondo.id, D1, 10)
    assert r.status_code == 201
    assert Decimal(r.json()["price"]) == 100
    comprar(client, pid, fondo.id, D1 + timedelta(days=10), 10, price=110)
    comprar(client, pid, fondo.id, D1 + timedelta(days=20), 5, price=120, type_="sell")

    s = client.get(f"/api/portfolios/{pid}/summary").json()
    pos = s["positions"][0]
    assert pos["quantity"] == 15
    assert pos["avg_price"] == pytest.approx(105)
    assert pos["last_price"] == 129  # último precio publicado
    assert s["value"] == pytest.approx(15 * 129)
    assert s["invested"] == pytest.approx(1000 + 1100 - 600)
    assert s["realized_pnl"] == pytest.approx(5 * (120 - 105))
    assert s["xirr"] is not None

    hist = client.get(f"/api/portfolios/{pid}/history", params={"benchmark_id": fondo.id}).json()
    assert hist[0]["date"] == D1.isoformat()
    # Comparar con el mismo fondo da el mismo valor
    assert hist[-1]["benchmark_value"] == pytest.approx(hist[-1]["value"])


def test_no_se_puede_vender_lo_que_no_se_tiene(client, fondo):
    pid = crear_cartera(client)
    comprar(client, pid, fondo.id, D1, 10)
    r = comprar(client, pid, fondo.id, D1 + timedelta(days=1), 11, type_="sell")
    assert r.status_code == 422


def test_borrar_una_compra_que_deja_ventas_sin_respaldo(client, fondo):
    pid = crear_cartera(client)
    compra = comprar(client, pid, fondo.id, D1, 10).json()
    comprar(client, pid, fondo.id, D1 + timedelta(days=1), 5, type_="sell")
    r = client.delete(f"/api/portfolios/{pid}/transactions/{compra['id']}")
    assert r.status_code == 422
    assert len(client.get(f"/api/portfolios/{pid}/transactions").json()) == 2


def test_fechas_futuras_y_sin_precio(client, fondo):
    pid = crear_cartera(client)
    assert comprar(client, pid, fondo.id, date.today() + timedelta(days=1), 1).status_code == 422
    assert comprar(client, pid, fondo.id, D1 - timedelta(days=30), 1).status_code == 422


def test_nombres_repetidos(client):
    crear_cartera(client, "MyInvestor", "real")
    r = client.post("/api/portfolios", json={"name": "MyInvestor"})
    assert r.status_code == 409


def test_no_se_ven_carteras_de_otros_usuarios(client, session):
    pid = crear_cartera(client)
    otro = User(name="Otro")
    session.add(otro)
    session.flush()
    from app.models import Portfolio

    ajena = Portfolio(user_id=otro.id, name="Ajena")
    session.add(ajena)
    session.flush()
    ids = [p["id"] for p in client.get("/api/portfolios").json()]
    assert pid in ids and ajena.id not in ids
    assert client.get(f"/api/portfolios/{ajena.id}/summary").status_code == 404


def test_precio_en_una_fecha(client, fondo):
    r = client.get(f"/api/instruments/{fondo.id}/price", params={"on": "2026-01-07"})
    assert Decimal(r.json()["close"]) == 102
