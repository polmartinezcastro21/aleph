from app.analysis import scenario


def test_valor_del_escenario():
    # Ventas de 100 que crecen un 10 % 5 años, margen del 10 %, PER 15, 10 acciones.
    r = scenario.value(100, 10, 0.10, 0.10, 15, price=20)
    assert abs(r.revenue - 161.051) < 1e-6 and abs(r.earnings - 16.1051) < 1e-6
    assert abs(r.future_price - 24.15765) < 1e-6
    assert abs(r.fair_value - 24.15765 / 1.09**5) < 1e-6
    assert abs(r.annual_return - ((24.15765 / 20) ** 0.2 - 1)) < 1e-9


def test_sin_beneficio_no_hay_rentabilidad():
    r = scenario.value(100, 10, 0.0, -0.05, 15, price=20)
    assert r.future_price == 0 and r.annual_return is None and r.upside == -1


def test_escenarios_de_partida():
    p = scenario.presets({"revenue_cagr": 0.06, "net_margin": 0.12, "pe": 18}, 14, 16, 0.10)
    assert p["base"] == {"revenue_growth": 0.08, "net_margin": 0.12, "exit_pe": 16}
    assert (
        p["pesimista"]["revenue_growth"]
        < p["base"]["revenue_growth"]
        < p["optimista"]["revenue_growth"]
    )
    # Sin datos: supuestos prudentes por defecto.
    assert scenario.presets({}, None, None, None)["base"] == {
        "revenue_growth": 0.03, "net_margin": 0.08, "exit_pe": 15.0,
    }  # fmt: skip


def test_revision_frente_a_la_realidad():
    checks = scenario.review(100, 0.10, 0.15, 1, revenue_now=112, margin_now=0.12)
    assert checks[0]["ok"] and "12,0" not in checks[0]["text"]  # ventas: +12 % > +10 %
    assert not checks[1]["ok"]  # margen: 12 % frente a 15 % esperado
    assert scenario.review(100, 0.10, 0.15, 0, None, None) == []
