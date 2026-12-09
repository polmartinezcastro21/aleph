from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.config import settings
from app.db import get_session
from app.exports.excel import month_ends
from app.main import app
from app.models import Instrument, InstrumentType, Price

D1 = date(2025, 1, 6)


@pytest.fixture
def client(session):
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def etf(session):
    inst = Instrument(type=InstrumentType.ETF, ticker="XLS.T", name="ETF Excel", data_source="t")
    session.add(inst)
    session.flush()
    for i in range(300):
        session.add(Price(instrument_id=inst.id, date=D1 + timedelta(days=i), close=50 + i / 10))
    session.flush()
    return inst


def test_fines_de_mes():
    assert month_ends(date(2025, 1, 15), date(2025, 3, 10)) == [
        date(2025, 1, 31), date(2025, 2, 28), date(2025, 3, 10),
    ]  # fmt: skip


def test_excel_con_todo_y_mes_a_mes(client, etf, session):
    pid = client.post("/api/portfolios", json={"name": "Real", "kind": "real"}).json()["id"]
    body = {"instrument_id": etf.id, "type": "buy", "date": D1.isoformat(), "quantity": 10,
            "price": 50}  # fmt: skip
    client.post(f"/api/portfolios/{pid}/transactions", json=body)
    venta = body | {"type": "sell", "date": (D1 + timedelta(days=40)).isoformat(),
                    "quantity": 4, "price": 60}  # fmt: skip
    assert client.post(f"/api/portfolios/{pid}/transactions", json=venta).status_code == 201

    # El archivo del ordenador (en los tests, una carpeta temporal).
    r = client.post("/api/export/excel/refresh")
    assert r.status_code == 200, r.text
    path = Path(settings.excel_path)
    assert path.exists() and "cartera-tests" in path.name

    r = client.get("/api/export/excel")
    assert r.status_code == 200 and r.content[:2] == b"PK"  # un .xlsx es un zip
    out = Path(settings.excel_path).with_name("descarga.xlsx")
    out.write_bytes(r.content)
    wb = load_workbook(out)
    assert {"Resumen", "Evolución", "Posiciones", "Operaciones", "Impuestos por mes"} <= set(
        wb.sheetnames
    )
    assert wb["Evolución"].max_row >= 3  # varios meses

    months = client.get("/api/tax/months").json()
    feb = next(m for m in months if m["month"] == "2025-02")
    assert feb["gains"] == pytest.approx(40)  # 4 × (60 − 50)
    assert feb["ytd_tax"] == pytest.approx(40 * 0.19)

    pdf = client.get("/api/tax/report.pdf", params={"year": 2025, "month": 2})
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert "2025-02" in pdf.headers["content-disposition"]
