# ruff: noqa: E501 - datos de prueba más legibles en una línea
from datetime import date

import pytest

from app.models import MacroObservation
from tests.test_api_portfolios import client, comprar, crear_cartera, fondo  # noqa: F401

D1 = date(2026, 1, 5)


def test_como_voy(client, fondo, session):  # noqa: F811
    pid = crear_cartera(client, "Real", "real")
    comprar(client, pid, fondo.id, D1, 10)  # el último precio es 129; el anterior, 128
    session.add_all([MacroObservation(series="ibex", date=date(2026, 12, 10), value=10000),
                     MacroObservation(series="ibex", date=date(2026, 12, 11), value=10100)])  # fmt: skip
    session.flush()
    client.post("/api/wealth/items", json={"kind": "hipoteca", "name": "Casa", "value": 1000})
    r = client.get("/api/home").json()
    assert r["investments"] == pytest.approx(1290)
    assert r["change_today"] == pytest.approx(10) and r["change_today_pct"] == pytest.approx(
        1 / 128
    )
    assert r["movers"][0]["name"] == "Fondo Test"
    assert r["net_worth"] == pytest.approx(290)
    assert r["market"][0] == {
        "key": "ibex",
        "label": "IBEX 35",
        "value": 10100.0,
        "date": "2026-12-11",
        "change": pytest.approx(0.01),
    }
