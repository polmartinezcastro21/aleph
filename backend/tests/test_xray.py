# ruff: noqa: E501 - datos de prueba más legibles en una línea
from app.funds.xray import Holding, overlap, xray

MUNDIAL = Holding(1, "Fondo mundial", "W", "fund", 1000, "global",
                  [{"symbol": "AAPL", "name": "Apple Inc", "weight": 0.05}, {"symbol": "MSFT", "name": "Microsoft Corp", "weight": 0.04}],
                  {"technology": 0.3, "financial_services": 0.7}, {"stockPosition": 1.0})  # fmt: skip
SP500 = Holding(2, "Fondo S&P 500", "S", "fund", 1000, "sp500",
                [{"symbol": "AAPL", "name": "Apple Inc", "weight": 0.07}], {"technology": 0.5, "healthcare": 0.5}, {"stockPosition": 1.0})  # fmt: skip
BONOS = Holding(3, "Bonos euro", "B", "fund", 500, "euro_gov_bonds", [], {}, {"bondPosition": 1.0})
APPLE = Holding(4, "Apple", "AAPL", "stock", 500, sector="Technology", country="United States")


def test_suma_las_empresas_de_todos_los_fondos_y_las_directas():
    x = xray([MUNDIAL, SP500, APPLE])
    apple = x["companies"][0]
    assert apple["name"] == "Apple Inc" and apple["value"] == 50 + 70 + 500
    assert apple["via"] == ["Fondo S&P 500", "Fondo mundial", "directa"]
    assert abs(x["top_coverage"] - (90 + 70) / 2000) < 1e-9


def test_zonas_sectores_y_activos():
    x = xray([MUNDIAL, SP500, BONOS])
    zones = {z["name"]: z["value"] for z in x["zones"]}
    assert zones["EE. UU."] == 720 + 1000 and zones["Europa"] == 150 + 500
    sectors = {s["name"]: s["value"] for s in x["sectors"]}
    assert sectors["Technology"] == 300 + 500 and "Bonos" in {a["name"] for a in x["assets"]}


def test_solapamiento():
    assert overlap(MUNDIAL, MUNDIAL) == 1
    assert abs(overlap(MUNDIAL, SP500) - 0.72) < 1e-9
    assert overlap(MUNDIAL, BONOS) == 0  # acciones y bonos no se pisan
    x = xray([MUNDIAL, SP500])
    assert any("se parecen en un 72%" in n["text"] for n in x["notes"])
    assert x["notes"][0]["tone"] == "warn"  # 86 % en EE. UU.


def test_cartera_vacia():
    assert xray([])["total"] == 0
