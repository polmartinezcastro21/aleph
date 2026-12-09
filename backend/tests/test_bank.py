from datetime import date

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook

from app.api.bank import get_bank
from app.api.instruments import get_provider
from app.bank import service as bank_service
from app.bank.enable import BankTransaction, parse_transaction
from app.db import get_session
from app.main import app
from app.models import Instrument, InstrumentType, Price
from tests.fakes import FakeProvider


class FakeBank:
    def __init__(self):
        self.started = []

    def banks(self, country="ES"):
        return ["MyInvestor", "Santander"]

    def start(self, bank, country, redirect_url, state, days=180):
        self.started.append(state)
        return f"https://banco.example/autorizar?state={state}"

    def create_session(self, code):
        assert code == "codigo-ok"
        return {
            "session_id": "ses-1",
            "access": {"valid_until": "2027-06-01T00:00:00Z"},
            "accounts": [
                {"uid": "acc-1", "name": "Cuenta", "account_id": {"iban": "ES00123456789"}}
            ],
        }

    def transactions(self, uid, since):
        return [
            BankTransaction(date(2026, 11, 2), "MERCADONA VALENCIA", -40.5, "r1"),
            BankTransaction(date(2026, 11, 3), "NOMINA EMPRESA", 1500.0, "r2"),
        ]


def test_movimiento_del_banco_a_nuestro_formato():
    t = parse_transaction({
        "booking_date": "2026-11-02",
        "transaction_amount": {"amount": "40.50", "currency": "EUR"},
        "credit_debit_indicator": "DBIT",
        "creditor": {"name": "MERCADONA"},
        "remittance_information": ["COMPRA TARJ. 1234"],
        "entry_reference": "abc",
    })  # fmt: skip
    assert t.amount == -40.5 and t.description == "MERCADONA COMPRA TARJ. 1234"
    assert t.reference == "abc"
    assert parse_transaction({"booking_date": "2026-11-02"}) is None


@pytest.fixture
def client(session, monkeypatch):
    fake = FakeBank()
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_bank] = lambda: fake
    app.dependency_overrides[get_provider] = lambda: FakeProvider()
    monkeypatch.setattr(bank_service, "client", lambda: fake)
    yield TestClient(app), fake
    app.dependency_overrides.clear()


def test_conectar_el_banco_y_traer_movimientos(client):
    c, fake = client
    r = c.post("/api/bank/connect", json={"bank": "MyInvestor"})
    assert r.status_code == 200 and r.json()["url"].startswith("https://banco.example")
    state = fake.started[0]
    back = c.get("/api/bank/callback", params={"state": state, "code": "codigo-ok"},
                 follow_redirects=False)  # fmt: skip
    assert back.status_code in (302, 307) and back.headers["location"].endswith("banco=ok")

    st = c.get("/api/bank/status").json()
    (conn,) = st["connections"]
    assert conn["bank"] == "MyInvestor" and conn["accounts"][0]["iban"] == "···6789"
    movs = c.get("/api/expenses/movements", params={"month": "2026-11"}).json()
    assert {m["description"] for m in movs} >= {"MERCADONA VALENCIA", "NOMINA EMPRESA"}

    # Volver a sincronizar no duplica nada.
    again = c.post("/api/bank/sync").json()
    assert again["created"] == 0 and again["errors"] == []
    # Una vuelta con un "state" desconocido no hace nada.
    bad = c.get("/api/bank/callback", params={"state": "otro", "code": "x"}, follow_redirects=False)
    assert bad.headers["location"].endswith("banco=error")


def test_carpeta_vigilada(client, session, tmp_path, monkeypatch):
    c, _ = client
    monkeypatch.setattr(bank_service, "watch_dir", lambda: tmp_path)
    fondo = Instrument(type=InstrumentType.FUND, ticker="FV.T", name="Fondo Vigilado",
                       isin="IE00BYX5NX33", data_source="t")  # fmt: skip
    session.add(fondo)
    session.flush()
    session.add(Price(instrument_id=fondo.id, date=date(2026, 11, 2), close=10))
    session.flush()
    c.post("/api/portfolios", json={"name": "MyInvestor", "kind": "real", "broker": "MyInvestor"})

    (tmp_path / "movimientos-banco.csv").write_bytes(
        b"Fecha;Concepto;Importe\n04/11/2026;RECIBO DIGI;-20,00\n"
    )
    wb = Workbook()
    wb.active.append(["Fecha operación", "Tipo de operación", "ISIN", "Participaciones", "Precio"])
    wb.active.append(["02/11/2026", "Suscripción", "IE00BYX5NX33", "3", "10,00"])
    wb.save(tmp_path / "operaciones-inversis.xlsx")
    (tmp_path / "otra-cosa.csv").write_bytes(b"hola;mundo\n1;2\n")

    files = {f["file"]: f for f in c.post("/api/bank/scan").json()["files"]}
    assert files["movimientos-banco.csv"]["kind"] == "banco"
    assert files["movimientos-banco.csv"]["created"] == 1
    assert files["operaciones-inversis.xlsx"]["kind"] == "inversiones"
    assert files["operaciones-inversis.xlsx"]["created"] == 1
    assert files["otra-cosa.csv"]["kind"] == "desconocido"
    # Cada archivo se procesa una sola vez.
    assert c.post("/api/bank/scan").json()["files"] == []
