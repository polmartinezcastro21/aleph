import io
import json
from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook

from app.api.instruments import get_provider
from app.db import get_session
from app.importers.parse import classify, guess_mapping, parse_date, parse_number, parse_table
from app.importers.reader import read_table
from app.main import app
from app.models import Instrument, InstrumentType
from app.models import TransactionType as T
from tests.fakes import FakeProvider

# Un extracto parecido al de Inversis: título, filas vacías, cabeceras y números en español.
TABLE = [
    ["Consulta de operaciones de fondos"],
    ["Titular: X"],
    [],
    ["Fecha operación", "Fecha valor", "Tipo de operación", "Fondo", "ISIN", "Participaciones",
     "Valor liquidativo", "Importe bruto", "Comisión", "Divisa", "Estado"],
    ["02/11/2026", "03/11/2026", "Suscripción", "Fondo Global", "IE00B03HD191", "10,5",
     "100,00", "1.050,00", "0,00", "EUR", "Ejecutada"],
    ["04/11/2026", "05/11/2026", "Reembolso por traspaso", "Fondo Global", "IE00B03HD191",
     "5,25", "102,00", "535,50", "", "EUR", "Ejecutada"],
    ["06/11/2026", "06/11/2026", "Suscripción por traspaso", "Fondo Dos", "ES0000000002",
     "26,775", "20,00", "535,50", "", "EUR", "Ejecutada"],
    ["07/11/2026", "07/11/2026", "Suscripción", "Fondo Global", "IE00B03HD191", "1",
     "105,00", "105,00", "", "EUR", "Anulada"],
    ["Total", "", "", "", "", "", "", "1.690,50"],
]  # fmt: skip


def test_reconoce_las_columnas_y_las_filas():
    parsed = parse_table(TABLE)
    assert parsed.header_row == 3
    assert parsed.missing == []
    m = parsed.mapping
    assert m["date"] == [0]  # "Fecha operación", no "Fecha valor"
    assert m["name"] == [3] and m["price"] == [6] and m["amount"] == [7]
    first, out, into, cancelled = parsed.rows
    assert first.date == date(2026, 11, 2) and first.type == T.BUY
    assert first.quantity == pytest.approx(10.5) and first.price == pytest.approx(100)
    assert out.type == T.TRANSFER_OUT and into.type == T.TRANSFER_IN
    assert into.quantity == pytest.approx(26.775)
    assert cancelled.skip and "anulada" in cancelled.skip


def test_numeros_fechas_y_tipos():
    assert parse_number("1.234,56") == pytest.approx(1234.56)
    assert parse_number("1,234.56", comma=False) == pytest.approx(1234.56)
    assert parse_number("-12,5 €") == pytest.approx(-12.5)
    assert parse_number("") is None
    assert parse_date("31/12/2025") == date(2025, 12, 31)
    assert parse_date("2025-12-31") == date(2025, 12, 31)
    assert parse_date(datetime(2025, 1, 2, 10, 0)) == date(2025, 1, 2)
    assert classify("Compra de valores") == T.BUY
    assert classify("VENTA") == T.SELL
    assert classify("Dividendo bruto") == T.DIVIDEND
    assert classify("Traspaso salida") == T.TRANSFER_OUT
    assert classify("Comisión de custodia") is None


def test_precio_desde_el_importe_y_numeros_con_punto():
    table = [["Fecha", "Tipo", "ISIN", "Títulos", "Importe"],
             ["2026-01-05", "Compra", "US0378331005", "3", "450.30"]]  # fmt: skip
    (r,) = parse_table(table).rows
    assert r.price == pytest.approx(150.1)
    assert guess_mapping(table[0])["quantity"] == [3]


def test_sin_cabeceras_reconocibles_pide_asignarlas():
    table = [["a", "b", "c"], ["02/11/2026", "Compra", "3"]]
    parsed = parse_table(table)
    assert "date" in parsed.missing and parsed.rows == []
    manual = parse_table(table, {"date": [0], "type": [1], "quantity": [2], "amount": [2]})
    assert manual.rows[0].type == T.BUY


def test_lee_xlsx_html_y_csv():
    wb = Workbook()
    for row in TABLE:
        wb.active.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    assert read_table(buf.getvalue())[3][0] == "Fecha operación"

    html = (
        "<html><table><tr><th>Fecha</th><th>Tipo</th></tr>"
        "<tr><td>01/02/2026</td><td>Compra</td></tr></table>"
    )
    assert read_table(html.encode("cp1252")) == [["Fecha", "Tipo"], ["01/02/2026", "Compra"]]

    csv_text = "Fecha;Tipo;Importe\n01/02/2026;Compra;1.000,50\n"
    assert read_table(csv_text.encode("utf-8"))[1] == ["01/02/2026", "Compra", "1.000,50"]


# ---------- API ----------


@pytest.fixture
def client(session):
    provider = FakeProvider()
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_provider] = lambda: provider
    yield TestClient(app)
    app.dependency_overrides.clear()


def _xlsx(rows) -> bytes:
    wb = Workbook()
    for row in rows:
        wb.active.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_vista_previa_e_importacion(client, session):
    fondo_dos = Instrument(
        type=InstrumentType.FUND, ticker="DOS.F", name="Fondo Dos", isin="ES0000000002",
        data_source="t",
    )  # fmt: skip
    session.add(fondo_dos)
    session.flush()
    pid = client.post("/api/portfolios", json={"name": "MyInvestor", "kind": "real"}).json()["id"]
    files = {"file": ("operaciones.xlsx", _xlsx(TABLE))}

    r = client.post(f"/api/portfolios/{pid}/import/preview", files=files)
    assert r.status_code == 200, r.text
    rows = r.json()["rows"]
    assert [x["status"] for x in rows] == ["new_instrument", "new_instrument", "new", "skip"]
    assert rows[1]["pair"] == rows[2]["pair"] == 1

    keep = [x for x in rows if x["status"] in ("new", "new_instrument")]
    body = {
        "rows": [
            {k: x[k] for k in ("date", "type", "instrument_id", "isin", "quantity", "price",
                               "fees", "withholding", "pair")}
            for x in keep
        ]
    }  # fmt: skip
    r = client.post(f"/api/portfolios/{pid}/import", json=body)
    assert r.status_code == 201, r.text
    assert r.json() == {"created": 3, "new_instruments": ["Fondo Global"]}

    txs = client.get(f"/api/portfolios/{pid}/transactions").json()
    groups = {t["type"]: t["transfer_group"] for t in txs}
    assert groups["transfer_out"] is not None
    assert groups["transfer_out"] == groups["transfer_in"]

    # Volver a subir el mismo archivo: lo ya importado sale como repetido.
    again = client.post(f"/api/portfolios/{pid}/import/preview", files=files).json()["rows"]
    assert [x["status"] for x in again] == ["duplicate", "duplicate", "duplicate", "skip"]


def test_asignacion_manual_y_archivo_ilegible(client):
    pid = client.post("/api/portfolios", json={"name": "Otra", "kind": "real"}).json()["id"]
    table = [["a", "b", "c", "d"], ["02/11/2026", "Compra", "IE00B03HD191", "2"]]
    files = {"file": ("x.xlsx", _xlsx(table))}
    r = client.post(f"/api/portfolios/{pid}/import/preview", files=files).json()
    assert "date" in r["missing"]
    mapping = json.dumps({"date": [0], "type": [1], "isin": [2], "quantity": [3], "amount": [3]})
    r = client.post(
        f"/api/portfolios/{pid}/import/preview", files=files, data={"mapping": mapping}
    ).json()
    assert r["missing"] == [] and r["rows"][0]["status"] == "new_instrument"

    bad = client.post(
        f"/api/portfolios/{pid}/import/preview", files={"file": ("x.xls", b"\x00\x01basura")}
    )
    assert bad.status_code in (200, 422)
