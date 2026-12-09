from app import cli


def test_solo_descarga_lo_que_falta(monkeypatch, capsys):
    calls = []
    names = ("cmd_lab", "cmd_funds", "cmd_universe", "cmd_fundamentals", "cmd_fx", "cmd_update")
    for name in names:
        monkeypatch.setattr(cli, name, lambda args, n=name: calls.append(n) or 0)
    cli.cmd_market_data(None)
    # En la base de datos de tests no hay índices, fondos ni empresas: se pide todo.
    assert "cmd_lab" in calls and "cmd_funds" in calls and "cmd_fundamentals" in calls
    assert "Descargando" in capsys.readouterr().out
