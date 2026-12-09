from datetime import date, datetime

from fastapi.testclient import TestClient

from app.main import app
from app.reports.monthly import month_bounds, previous_month, render_pdf


def test_formato_espanol_de_numeros():
    from app.reports.monthly import _num

    assert _num(1234.5) == "1.234,50"
    assert _num(None) == "—"


def test_fechas_del_mes():
    assert month_bounds(2026, 2) == (date(2026, 2, 1), date(2026, 2, 28))
    assert previous_month(date(2026, 1, 3)) == (2025, 12)


def test_genera_un_pdf_valido(tmp_path):
    data = {
        "title": "Informe de noviembre de 2026",
        "period": (date(2026, 11, 1), date(2026, 11, 30)),
        "generated": datetime(2026, 12, 1, 19, 0),
        "portfolios": [
            {
                "name": "Práctica",
                "kind": "practice",
                "value": 1700.0,
                "invested": 900.0,
                "total_pnl": 800.0,
                "month": 0.012,
                "twr": 0.64,
                "xirr": 0.14,
                "positions": [("Vanguard Global Stock", 1000.0, 0.6, 0.7)],
                "history": [
                    (date(2026, 1, 1), 1500.0, 900.0),
                    (date(2026, 6, 1), 1600.0, 900.0),
                    (date(2026, 11, 30), 1700.0, 900.0),
                ],
            }
        ],
        "watched": [
            {
                "name": "Amper",
                "type": "stock",
                "last": 4.6,
                "last_date": date(2026, 11, 30),
                "month": -0.05,
                "ytd": 0.26,
            }
        ],
        "market": [
            {
                "name": "IBEX 35",
                "currency": "EUR",
                "last": 1,
                "last_date": None,
                "month": 0.01,
                "ytd": 0.2,
            }
        ],
        "alerts": [{"date": date(2026, 11, 5), "severity": "aviso", "title": "Amper cae un 6 %"}],
        "news_positive": [
            {
                "company": "Amper",
                "title": "Contrato de defensa",
                "source": "Expansión",
                "date": date(2026, 11, 3),
                "sentiment": 0.5,
            }
        ],
        "news_negative": [],
        "top_companies": [(80.0, "Logista", 0)],
    }
    path = render_pdf(data, tmp_path / "informe.pdf")
    content = path.read_bytes()
    assert content.startswith(b"%PDF") and len(content) > 10_000  # incluye el gráfico


def test_no_se_pueden_descargar_otros_archivos():
    client = TestClient(app)
    assert client.get("/api/reports/..%2F.env").status_code == 404
    assert client.get("/api/reports/secreto.txt").status_code == 404
