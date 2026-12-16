from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.alerts import rules
from app.db import get_session
from app.main import app
from app.models import Instrument, InstrumentType, Price

HOY = date(2026, 12, 9)


def test_caida_en_un_dia_segun_el_tipo():
    p = [(HOY - timedelta(days=1), 100.0), (HOY, 96.0)]  # -4 %
    assert rules.daily_drop(1, "Acción", InstrumentType.STOCK, p) == []  # umbral -5 %
    fondo = rules.daily_drop(2, "Fondo", InstrumentType.FUND, p)  # umbral -3 %
    assert len(fondo) == 1 and fondo[0].severity == "aviso"
    assert fondo[0].key == f"caida_dia:2:{HOY}"
    grave = rules.daily_drop(1, "X", InstrumentType.STOCK, [(HOY, 100.0), (HOY, 85.0)])
    assert grave[0].severity == "grave"  # -15 %: más del doble del umbral


def test_caida_desde_maximos_se_avisa_una_vez_por_maximo():
    pico = HOY - timedelta(days=100)
    p = [(pico - timedelta(days=i), 100.0) for i in range(30, 0, -1)] + [(pico, 120.0)]
    p += [(pico + timedelta(days=i), 120.0 - i * 0.3) for i in range(1, 100)]  # baja hasta ~90
    a = rules.drawdown_from_high(5, "Empresa", p)
    assert len(a) == 1 and a[0].key == f"caida_maximo:5:{pico}"
    assert rules.drawdown_from_high(5, "Empresa", p[:40]) == []  # aún no había caído un 20 %


def test_cambios_de_los_analistas():
    snaps = [
        rules.AnalystSnap(HOY - timedelta(days=10), 10.0, 5, 2.0),
        rules.AnalystSnap(HOY - timedelta(days=3), 10.5, 5, 2.0),
        rules.AnalystSnap(HOY, 12.0, 6, 1.4),
    ]
    a = rules.analyst_change(7, "Empresa", snaps)
    kinds = {d.key.split(":")[1] for d in a}
    assert kinds == {"objetivo", "recomendacion"}  # +20 % de objetivo y mejora de 0,6 puntos
    assert all(d.severity == "info" for d in a)  # son buenas noticias
    # Sin una foto de hace al menos 7 días, no se compara.
    assert rules.analyst_change(7, "Empresa", snaps[1:]) == []


def test_noticias_negativas_recientes():
    news = [
        rules.NewsLite(1, "Investigan a la empresa por fraude", "Medio", HOY, -1.0),
        rules.NewsLite(2, "Malos resultados", "Medio", HOY - timedelta(days=10), -0.5),
        rules.NewsLite(3, "Nuevo contrato", "Medio", HOY, 0.5),
    ]
    a = rules.negative_news(9, "Empresa", news, HOY)
    assert [d.key for d in a] == ["noticia:1"] and a[0].severity == "grave"


def test_errores_de_actualizacion():
    assert rules.update_errors(0, 100, HOY) == []
    assert rules.update_errors(3, 100, HOY)[0].severity == "info"
    assert rules.update_errors(40, 100, HOY)[0].severity == "grave"


@pytest.fixture
def client(session):
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_seguir_y_recibir_alertas_sin_repetir(client, session):
    inst = Instrument(type=InstrumentType.ETF, ticker="ETF.T", name="ETF Test", data_source="t")
    session.add(inst)
    session.flush()
    hoy = date.today()
    session.add_all(
        [
            Price(instrument_id=inst.id, date=hoy - timedelta(days=1), close=100),
            Price(instrument_id=inst.id, date=hoy, close=95),  # -5 % en un ETF
        ]
    )
    session.flush()

    assert client.put(f"/api/watchlist/{inst.id}").status_code == 204
    assert inst.id in client.get("/api/watchlist").json()

    assert client.post("/api/alerts/check").json()["new"] >= 1
    assert client.post("/api/alerts/check").json()["new"] == 0  # no se repite
    alerts = [a for a in client.get("/api/alerts").json() if a["instrument_id"] == inst.id]
    assert alerts[0]["kind"] == "caida_dia" and not alerts[0]["read"]

    unread = client.get("/api/alerts/unread").json()["unread"]
    client.post("/api/alerts/read", json={"ids": [alerts[0]["id"]]})
    assert client.get("/api/alerts/unread").json()["unread"] == unread - 1

    assert client.delete(f"/api/watchlist/{inst.id}").status_code == 204
    assert inst.id not in client.get("/api/watchlist").json()


def test_aviso_de_senales_de_peligro_una_vez_al_ano():
    from app.alerts import rules

    failed = ["Genera dinero de verdad", "Hay riesgo de quiebra"]
    d = rules.thesis_danger(7, "Nextil", "Señales de peligro", failed, 2026)
    assert len(d) == 1 and d[0].severity == "grave" and d[0].key == "tesis:7:2026"
    assert rules.thesis_danger(7, "Inditex", "Números sólidos", [], 2026) == []


def test_aviso_de_revision_de_previsiones():
    from app.alerts import rules

    up = rules.estimate_revision(3, "Nvidia", 0.08, "2026-12")
    assert len(up) == 1 and up[0].severity == "info" and "suben un 8 %" in up[0].title
    down = rules.estimate_revision(3, "Nvidia", -0.06, "2026-12")
    assert down[0].severity == "aviso" and "bajan" in down[0].title
    assert rules.estimate_revision(3, "Nvidia", 0.02, "2026-12") == []


def test_aviso_de_laboratorio_listo():
    assert rules.lab_ready(30, 1) == []
    d = rules.lab_ready(130, 4)
    assert [x.key for x in d] == ["laboratorio:revisiones", "laboratorio:estrategias"]
