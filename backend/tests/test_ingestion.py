from datetime import date, timedelta

import pytest
from sqlalchemy import func, select

from app.market_data.ingestion import (
    REFETCH_DAYS,
    InstrumentAlreadyExists,
    add_instrument,
    update_prices,
)
from app.market_data.provider import InstrumentNotFound, PriceBar
from app.models import IngestionStatus, InstrumentType, Price, PriceIngestion
from tests.fakes import FakeProvider


@pytest.fixture
def provider():
    return FakeProvider()


def contar_precios(session, instrument):
    return session.scalar(select(func.count()).where(Price.instrument_id == instrument.id))


def test_alta_por_isin(session, provider):
    inst = add_instrument(session, provider, "IE00B03HD191")
    assert inst.type == InstrumentType.FUND
    assert inst.ticker == "FUND.F"
    assert inst.data_source == "fake"


def test_alta_por_ticker_con_isin_manual(session, provider):
    inst = add_instrument(session, provider, "amp.mc", isin="es0109260531")
    assert inst.isin == "ES0109260531"


def test_no_se_duplican_instrumentos(session, provider):
    add_instrument(session, provider, "IE00B03HD191")
    with pytest.raises(InstrumentAlreadyExists):
        add_instrument(session, provider, "IE00B03HD191")


def test_instrumento_inexistente(session, provider):
    with pytest.raises(InstrumentNotFound):
        add_instrument(session, provider, "NOEXISTE")


def test_primera_carga_descarga_todo_el_historico(session, provider):
    inst = add_instrument(session, provider, "IE00B03HD191")
    result = update_prices(session, provider, inst)
    assert result.status == IngestionStatus.OK
    assert result.rows_saved == 10
    assert contar_precios(session, inst) == 10
    assert provider.calls == [("FUND.F", None)]


def test_actualizacion_incremental_sin_duplicar(session, provider):
    inst = add_instrument(session, provider, "IE00B03HD191")
    update_prices(session, provider, inst)
    # La fuente corrige el último precio y publica uno nuevo.
    ultimo = provider.prices["FUND.F"][-1]
    provider.prices["FUND.F"][-1] = PriceBar(ultimo.date, 999.0)
    provider.prices["FUND.F"].append(PriceBar(ultimo.date + timedelta(days=1), 1000.0))

    update_prices(session, provider, inst)

    assert provider.calls[-1] == ("FUND.F", ultimo.date - timedelta(days=REFETCH_DAYS))
    assert contar_precios(session, inst) == 11
    corregido = session.get(Price, (inst.id, ultimo.date))
    session.refresh(corregido)
    assert corregido.close == 999


def test_historicos_muy_largos_se_guardan_por_bloques(session, provider):
    # 30.000 días × 4 datos superaría el límite de 65.535 valores por consulta de PostgreSQL.
    provider.prices["FUND.F"] = [
        PriceBar(date(1930, 1, 1) + timedelta(days=i), 100.0 + i % 7, None) for i in range(30_000)
    ]
    inst = add_instrument(session, provider, "IE00B03HD191")
    result = update_prices(session, provider, inst)
    assert result.status != IngestionStatus.ERROR, result.message
    assert contar_precios(session, inst) == 30_000


def test_un_error_de_la_fuente_queda_registrado(session, provider):
    inst = add_instrument(session, provider, "IE00B03HD191")
    provider.fail = True
    result = update_prices(session, provider, inst)
    assert result.status == IngestionStatus.ERROR
    log = session.scalar(select(PriceIngestion).where(PriceIngestion.instrument_id == inst.id))
    assert log.status == IngestionStatus.ERROR
    assert "sin conexión" in log.message


def test_datos_sospechosos_se_guardan_con_aviso(session, provider):
    provider.prices["AMP.MC"].append(PriceBar(date(2026, 11, 4), 9.9))  # +115 %
    inst = add_instrument(session, provider, "AMP.MC")
    result = update_prices(session, provider, inst)
    assert result.status == IngestionStatus.WARNING
    assert result.rows_saved == 3
