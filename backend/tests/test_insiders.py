# ruff: noqa: E501 - datos de prueba más legibles en una línea
from datetime import date
from types import SimpleNamespace

from app.alerts import rules
from app.fundamentals.insiders import classify, insider_metrics


def test_clasificar_operaciones():
    assert (
        classify("Purchase at price 10.00 per share.", "GARCIA JUAN", "Indra Sistemas") == "compra"
    )
    assert classify("Sale at price 350.37 per share.", "NEWSTEAD JENNIFER", "Apple Inc.") == "venta"
    assert (
        classify("Sold at price 13.81 per share.", "Olaizola (Juan Maria)", "Banco Santander, S.A.")
        == "venta"
    )
    assert classify("", "Banco Santander S.A.", "Banco Santander, S.A.") == "recompra"
    assert classify("Stock Gift at price 0.00 per share.", "COOK TIMOTHY", "Apple Inc.") == "otra"


def trade(kind, value, day=date(2026, 12, 5)):
    return SimpleNamespace(
        kind=kind, value=value, date=day, insider="García", position="Consejero", key="k1"
    )


def test_metricas_y_alerta_de_compra():
    m = insider_metrics(
        [trade("compra", 50_000), trade("venta", 20_000), trade("recompra", 1e6)], 1e8
    )
    assert m["insider_buys_6m"] == 1 and m["insider_sells_6m"] == 1
    assert m["insider_net_6m"] == (50_000 - 20_000) / 1e8
    (a,) = rules.insider_buy(9, "Indra", [trade("compra", 50_000)], date(2026, 12, 10))
    assert "ha comprado acciones" in a.title and a.key == "directivos:9:k1"
    assert (
        rules.insider_buy(9, "Indra", [trade("compra", 1, date(2026, 10, 1))], date(2026, 12, 10))
        == []
    )
