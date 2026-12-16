# ruff: noqa: E501 - datos de prueba más legibles en una línea
import pytest

from app.funds import ingestion
from app.funds.service import is_etf, list_funds
from app.models import Instrument
from tests.fakes import FakeProvider


def test_anadir_un_fondo_por_isin(session):
    inst = ingestion.add_fund(session, FakeProvider(), "IE00B03HD191", "global", None, fetch=lambda t: {"expense_ratio": 0.12})
    row = next(r for r in list_funds(session) if r["id"] == inst.id)
    assert row["category"] == "global" and row["category_group"] == "Acciones de todo el mundo"
    assert row["is_etf"] and not row["transferable"]  # FUND.F no empieza por «0P»: cuenta como ETF
    assert row["expense_ratio"] == pytest.approx(0.12)
    assert row["index_name"].startswith("Renta variable global")


def test_no_se_anaden_acciones_ni_isin_desconocidos(session):
    with pytest.raises(ValueError, match="acción"):
        ingestion.add_fund(session, FakeProvider(), "AMP.MC", "global", None, fetch=lambda t: {})
    with pytest.raises(ValueError, match="No se encuentra"):
        ingestion.add_fund(session, FakeProvider(), "IE0000000000", "global", None, fetch=lambda t: {})


def test_fondo_o_etf_por_su_cotizacion():
    assert not is_etf(Instrument(ticker="0P00000WLG.F"))
    assert is_etf(Instrument(ticker="VWCE.DE"))
