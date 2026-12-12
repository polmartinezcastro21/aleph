# ruff: noqa: E501 - datos de prueba más legibles en una línea
from datetime import date

from app import strategies
from app.models import Instrument, InstrumentType, Price, StrategyRebalance


def fila(i, name, thesis="Números sólidos", score=3, health=4, moat=None, **factors):
    return {
        "id": i,
        "name": name,
        "ticker": f"T{i}",
        "factors": factors,
        "thesis": thesis,
        "thesis_score": score,
        "health": health,
        "moat": moat,
    }


def test_no_compra_dos_veces_la_misma_empresa():
    rows = [
        fila(1, "ASML Holding N.V.", quality=90),
        fila(2, "ASML", quality=95),
        fila(3, "Banco Santander", quality=80),
        fila(4, "Banco Sabadell", quality=70),
    ]
    picked = strategies._top(rows, lambda r: r["factors"]["quality"])
    assert [r["id"] for r in picked] == [2, 3, 4]


def test_reglas():
    rows = [
        fila(1, "Uno", score=5, value=10, quality=50),
        fila(2, "Dos", thesis="Señales de peligro", score=-3, value=99),
        fila(3, "Tres", thesis="Mixta", score=1, health=2, value=80),
        fila(4, "Cuatro", score=5, value=60, quality=90, moat="amplio"),
    ]
    by = {s.key: s for s in strategies.STRATEGIES}
    assert [r["id"] for r in by["tesis"].pick(rows)] == [4, 1]  # empate en la tesis: más calidad
    assert [r["id"] for r in by["valor"].pick(rows)] == [4, 1]  # sin peligro ni salud débil
    assert [r["id"] for r in by["foso"].pick(rows)] == [4]


def test_valor_encadenando_compras_mensuales():
    prices = {1: [(date(2026, 1, 1), 10.0), (date(2026, 2, 2), 12.0), (date(2026, 3, 2), 6.0)],
              2: [(date(2026, 1, 1), 20.0), (date(2026, 2, 2), 20.0)],
              3: [(date(2026, 2, 2), 5.0), (date(2026, 3, 2), 10.0)]}  # fmt: skip
    rebalances = [
        (date(2026, 1, 1), [{"id": 1, "price": 10.0}, {"id": 2, "price": 20.0}]),
        (date(2026, 2, 2), [{"id": 3, "price": 5.0}]),
    ]
    series = dict(strategies.track(rebalances, prices, date(2026, 3, 2)))
    assert series[date(2026, 1, 1)] == 10_000
    assert series[date(2026, 2, 2)] == 11_000  # (+20 % y 0 %) / 2
    assert series[date(2026, 3, 2)] == 22_000  # después todo en la 3, que dobla


def test_compra_una_vez_al_mes(session):
    inst = Instrument(type=InstrumentType.STOCK, ticker="AAA", name="Alfa", data_source="t")
    session.add(inst)
    session.flush()
    session.add(Price(instrument_id=inst.id, date=date(2026, 12, 10), close=50, adj_close=50))
    session.flush()
    rows = [
        fila(
            inst.id,
            "Alfa",
            quality=90,
            value=90,
            momentum=90,
            growth=90,
            solvency=90,
            stability=90,
            moat="amplio",
        )
    ]
    done = strategies.rebalance_if_due(session, date(2026, 12, 12), rows)
    assert set(done) == {"tesis", "equilibrada", "foso", "valor", "momento", "todas"}
    assert strategies.rebalance_if_due(session, date(2026, 12, 20), rows) == []
    r = session.get(StrategyRebalance, ("tesis", date(2026, 12, 12)))
    assert r.holdings == [{"id": inst.id, "name": "Alfa", "ticker": f"T{inst.id}", "price": 50.0}]
    o = strategies.overview(session, date(2026, 12, 12))
    assert o["strategies"][0]["value"] == 10_000 and o["benchmark"]["companies"] == 1
