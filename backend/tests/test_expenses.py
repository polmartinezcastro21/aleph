import pytest
from fastapi.testclient import TestClient

from app.db import get_session
from app.expenses.classify import merchant_key
from app.main import app

CSV = (
    b"Fecha;Concepto;Importe;Saldo\n"
    b"02/11/2026;COMPRA TARJ. 1234 MERCADONA VALENCIA;-45,30;1.000,00\n"
    b"03/11/2026;NOMINA EMPRESA SL;1.500,00;2.500,00\n"
    b"04/11/2026;TRANSFERENCIA A MYINVESTOR;-300,00;2.200,00\n"
    b"05/11/2026;PAGO TIENDA RARA 77;-20,00;2.180,00\n"
)


@pytest.fixture
def client(session):
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_concepto_a_comercio():
    assert merchant_key("COMPRA TARJ. 4B*1234 MERCADONA VALENCIA 12/03") == "mercadona valencia"


def test_importar_clasificar_y_aprender(client):
    r = client.post("/api/expenses/import", files={"file": ("banco.csv", CSV)})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["created"] == 4 and body["categorized"] == 3
    again = client.post("/api/expenses/import", files={"file": ("banco.csv", CSV)}).json()
    assert again["created"] == 0 and again["duplicates"] == 4

    cats = {c["name"]: c["id"] for c in client.get("/api/expenses/categories").json()}
    movs = client.get("/api/expenses/movements", params={"month": "2026-11"}).json()
    by_desc = {m["description"]: m for m in movs}
    assert by_desc["COMPRA TARJ. 1234 MERCADONA VALENCIA"]["category_id"] == cats["Supermercado"]
    rara = by_desc["PAGO TIENDA RARA 77"]
    assert rara["category_id"] is None
    r = client.patch(
        f"/api/expenses/movements/{rara['id']}",
        json={"category_id": cats["Compras"], "remember": True},
    )
    assert r.json()["pattern"] == "tienda rara"

    s = client.get("/api/expenses/summary", params={"month": "2026-11"}).json()
    assert s["current"]["income"] == pytest.approx(1500)
    assert s["current"]["expenses"] == pytest.approx(65.30)
    assert s["current"]["invested"] == pytest.approx(300)
    assert s["uncategorized"] == 0
