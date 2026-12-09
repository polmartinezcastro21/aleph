from datetime import date

from app.market_data.provider import PriceBar
from app.market_data.quality import check_prices

HOY = date(2026, 12, 7)


def test_datos_correctos_no_dan_avisos():
    bars = [PriceBar(date(2026, 12, 1), 10.0), PriceBar(date(2026, 12, 2), 10.2)]
    report = check_prices(bars, today=HOY)
    assert len(report.valid) == 2
    assert not report.has_issues


def test_descarta_precios_invalidos_y_fechas_futuras():
    bars = [
        PriceBar(date(2026, 12, 1), float("nan")),
        PriceBar(date(2026, 12, 2), 0.0),
        PriceBar(date(2026, 12, 3), -5.0),
        PriceBar(date(2026, 12, 4), 10.0),
        PriceBar(date(2026, 12, 9), 10.0),
    ]
    report = check_prices(bars, today=HOY)
    assert [b.date for b in report.valid] == [date(2026, 12, 4)]
    assert len(report.discarded) == 4


def test_avisa_de_saltos_y_huecos_pero_los_guarda():
    bars = [
        PriceBar(date(2026, 10, 1), 10.0),
        PriceBar(date(2026, 10, 2), 20.0),  # +100 %
        PriceBar(date(2026, 11, 2), 20.0),  # 31 días sin datos
    ]
    report = check_prices(bars, today=HOY)
    assert len(report.valid) == 3
    assert len(report.warnings) == 2


def test_ordena_y_quita_fechas_repetidas():
    bars = [
        PriceBar(date(2026, 12, 2), 11.0),
        PriceBar(date(2026, 12, 1), 10.0),
        PriceBar(date(2026, 12, 2), 11.5),
    ]
    report = check_prices(bars, today=HOY)
    assert [(b.date.day, b.close) for b in report.valid] == [(1, 10.0), (2, 11.5)]


def test_precio_imposible_se_descarta():
    from datetime import date

    from app.market_data.provider import PriceBar
    from app.market_data.quality import check_prices

    r = check_prices([PriceBar(date(2026, 1, 2), 5.0, 5.0), PriceBar(date(2026, 1, 5), 3e14, 3e14)])
    assert [b.date for b in r.valid] == [date(2026, 1, 2)]
    assert r.discarded
