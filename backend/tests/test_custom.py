import pytest
from fastapi.testclient import TestClient

from app.analysis import custom
from app.analysis.service import clear_cache
from app.db import get_session
from app.main import app
from app.models import Instrument, InstrumentType, UniverseMember


@pytest.fixture
def client(session):
    app.dependency_overrides[get_session] = lambda: session
    clear_cache()
    yield TestClient(app)
    app.dependency_overrides.clear()
    clear_cache()


def test_el_buscador_de_anadidas_solo_muestra_las_tuyas(client, session):
    mia = Instrument(type=InstrumentType.STOCK, ticker="RACE", name="Ferrari", data_source="t")
    otra = Instrument(type=InstrumentType.STOCK, ticker="ITX.MC", name="Inditex", data_source="t")
    session.add_all([mia, otra])
    session.flush()
    session.add_all([UniverseMember(universe="mine", instrument_id=mia.id),
                     UniverseMember(universe="es", instrument_id=otra.id)])  # fmt: skip
    session.flush()
    names = [r["name"] for r in client.get("/api/analysis/screener?universe=mine").json()]
    assert names == ["Ferrari"]
    assert custom.universe_of(session, mia.id) == "mine"
    assert custom.universe_of(session, otra.id) == "es"


def test_tickers_raros_se_rechazan(client, session):
    with pytest.raises(ValueError):
        custom.add_company(session, "DROP TABLE;", None, None)
