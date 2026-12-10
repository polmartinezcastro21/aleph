from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.db import get_session
from app.main import app
from app.models import Instrument, InstrumentType, Price

D1 = date(2025, 1, 6)


@pytest.fixture
def client(session):
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


def instrumento(session, ticker, type_, start_price, step):
    inst = Instrument(type=type_, ticker=ticker, name=ticker, data_source="t")
    session.add(inst)
    session.flush()
    for i in range(400):
        price = start_price + step * i
        session.add(Price(instrument_id=inst.id, date=D1 + timedelta(days=i), close=price))
    session.flush()
    return inst


@pytest.fixture
def fondos(session):
    return (
        instrumento(session, "FONDO.A", InstrumentType.FUND, 10, 0.01),
        instrumento(session, "FONDO.B", InstrumentType.FUND, 20, 0.01),
        instrumento(session, "ETF.C", InstrumentType.ETF, 50, 0.0),
    )


def cartera(client, kind="real", name="MyInvestor"):
    return client.post("/api/portfolios", json={"name": name, "kind": kind}).json()["id"]


def operar(client, pid, inst_id, day, qty, type_="buy", **extra):
    body = {"instrument_id": inst_id, "type": type_, "date": day.isoformat(), "quantity": qty}
    return client.post(f"/api/portfolios/{pid}/transactions", json=body | extra)


def test_traspaso_entre_fondos_no_genera_ganancia(client, fondos):
    a, b, _ = fondos
    pid = cartera(client)
    assert operar(client, pid, a.id, D1, 100, price=10).status_code == 201
    day = D1 + timedelta(days=100)  # A vale 11, B vale 21
    r = client.post(
        f"/api/portfolios/{pid}/transfers",
        json={
            "date": day.isoformat(),
            "from_instrument_id": a.id,
            "from_quantity": 100,
            "to_instrument_id": b.id,
        },
    )
    assert r.status_code == 201, r.text
    out, into = r.json()
    assert out["type"] == "transfer_out" and into["type"] == "transfer_in"
    assert out["transfer_group"] == into["transfer_group"]
    assert float(into["quantity"]) == pytest.approx(1100 / 21, rel=1e-6)

    report = client.get("/api/tax/report").json()
    assert report["disposals"] == []
    (t,) = report["transfers"]
    assert t["deferred_gain"] == pytest.approx(100)
    (pos,) = report["positions"]
    assert pos["instrument"]["id"] == b.id
    assert pos["cost"] == pytest.approx(1000)
    assert pos["lots"][0]["acquired"] == D1.isoformat()

    # La cartera sigue cuadrando: el traspaso no es dinero nuevo.
    summary = client.get(f"/api/portfolios/{pid}/summary").json()
    assert summary["invested"] == pytest.approx(1000, abs=0.01)

    # Borrar una de las dos operaciones borra el traspaso entero.
    assert client.delete(f"/api/portfolios/{pid}/transactions/{into['id']}").status_code == 204
    txs = client.get(f"/api/portfolios/{pid}/transactions").json()
    assert [t["type"] for t in txs] == ["buy"]


def test_solo_se_traspasan_fondos(client, fondos):
    a, _, etf = fondos
    pid = cartera(client)
    operar(client, pid, a.id, D1, 10, price=10)
    r = client.post(
        f"/api/portfolios/{pid}/transfers",
        json={
            "date": D1.isoformat(),
            "from_instrument_id": a.id,
            "from_quantity": 10,
            "to_instrument_id": etf.id,
        },
    )
    assert r.status_code == 422


def test_informe_con_venta_dividendo_y_solo_carteras_reales(client, fondos):
    a, _, etf = fondos
    real = cartera(client)
    practica = cartera(client, kind="practice", name="Práctica")
    operar(client, real, etf.id, D1, 10, price=50, fees=2)
    operar(client, real, etf.id, D1 + timedelta(days=30), 10, price=60, type_="sell")
    operar(
        client,
        real,
        etf.id,
        D1 + timedelta(days=10),
        10,
        type_="dividend",
        price=1,
        withholding=1.9,
    )
    operar(client, practica, a.id, D1, 10, price=10)
    operar(client, practica, a.id, D1 + timedelta(days=30), 10, price=100, type_="sell")

    report = client.get("/api/tax/report").json()
    (d,) = report["disposals"]  # la venta de la cartera de práctica no cuenta
    assert d["gain"] == pytest.approx(600 - 502)
    assert d["category"].startswith("ETF")
    (y,) = report["years"]
    assert y["gains"] == pytest.approx(98)
    assert y["dividends"] == pytest.approx(10)
    assert y["tax"] == pytest.approx(108 * 0.19)


def test_retencion_solo_en_dividendos(client, fondos):
    a, _, _ = fondos
    pid = cartera(client)
    assert operar(client, pid, a.id, D1, 10, price=10, withholding=1).status_code == 422


def test_simular_una_venta(client, fondos):
    a, _, _ = fondos
    pid = cartera(client)
    operar(client, pid, a.id, D1, 100, price=10)
    r = client.post("/api/tax/simulate", json={"instrument_id": a.id, "quantity": 50})
    assert r.status_code == 200, r.text
    s = r.json()
    assert s["cost"] == pytest.approx(500)
    assert s["gain"] > 0
    assert s["extra_tax"] == pytest.approx(s["gain"] * 0.19)

    demasiado = client.post("/api/tax/simulate", json={"instrument_id": a.id, "quantity": 500})
    assert demasiado.status_code == 422


def test_informe_fiscal_en_pdf(client, fondos):
    a, _, etf = fondos
    pid = cartera(client)
    operar(client, pid, etf.id, D1, 10, price=50)
    operar(client, pid, etf.id, D1 + timedelta(days=30), 5, price=60, type_="sell")
    r = client.get("/api/tax/report.pdf", params={"year": D1.year})
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF")
    assert client.get("/api/tax/report.pdf", params={"year": 1990}).status_code == 422


def test_perdidas_de_anos_anteriores_compensan_la_ganancia(client, fondos):
    a, _, _ = fondos
    pid = cartera(client)
    operar(client, pid, a.id, D1, 100, price=10)
    operar(client, pid, a.id, D1 + timedelta(days=100), 100, "sell", price=11)  # gana 100

    r = client.put("/api/tax/prior-losses", json=[
        {"year": 2023, "bucket": "gp", "amount": 60},
        {"year": 2020, "bucket": "gp", "amount": 500},  # caducada en 2025 (más de 4 años)
    ])  # fmt: skip
    assert r.status_code == 200 and len(r.json()) == 2
    (y2025, *_) = [y for y in client.get("/api/tax/report").json()["years"] if y["year"] == 2025]
    assert y2025["gp_balance"] == pytest.approx(40)
    assert [c["year"] for c in y2025["carry_used"]] == [2023]
    assert [c["year"] for c in y2025["carry_expired"]] == [2020]

    # No se aceptan años futuros ni repetidos; una lista vacía las borra.
    future = [{"year": 2999, "bucket": "gp", "amount": 1}]
    assert client.put("/api/tax/prior-losses", json=future).status_code == 422
    dup = [{"year": 2023, "bucket": "gp", "amount": 1}] * 2
    assert client.put("/api/tax/prior-losses", json=dup).status_code == 422
    assert client.put("/api/tax/prior-losses", json=[]).json() == []
