from datetime import date

import pytest
from sqlalchemy import func, select

from app.fundamentals.ingestion import load_universe, update_fundamentals
from app.fundamentals.provider import CompanyData, Profile, Snapshot, StatementItem, UniverseEntry
from app.models import (
    CompanyProfile,
    FinancialItem,
    IngestionStatus,
    MarketSnapshot,
    PeriodType,
    Statement,
    UniverseMember,
)

HOY = date(2026, 12, 8)


class FakeFundamentals:
    name = "fake"

    def __init__(self):
        self.entries = [
            UniverseEntry("AAA.MC", "Empresa A", 1e9),
            UniverseEntry("BBB.MC", "B", 5e8),
        ]
        self.fail = False
        self.revenue = 100.0

    def universe(self, code):
        return self.entries

    def company(self, ticker):
        if self.fail:
            raise ConnectionError("sin conexión")
        return CompanyData(
            Profile(sector="Technology", country="Spain", employees=50),
            Snapshot({"price": 10.0, "trailing_pe": 15.0, "analyst_count": 3, "target_mean": 12.0}),
            [
                StatementItem(
                    Statement.INCOME,
                    PeriodType.ANNUAL,
                    date(2025, 12, 31),
                    "Total Revenue",
                    self.revenue,
                ),
                StatementItem(
                    Statement.INCOME, PeriodType.ANNUAL, date(2024, 12, 31), "Total Revenue", 90.0
                ),
                StatementItem(
                    Statement.BALANCE, PeriodType.ANNUAL, date(2025, 12, 31), "Total Assets", 500.0
                ),
            ],
        )


@pytest.fixture
def provider():
    return FakeFundamentals()


def count(session, model, **filters):
    return session.scalar(select(func.count()).select_from(model).filter_by(**filters))


def test_cargar_universo_sin_duplicar(session, provider):
    assert load_universe(session, provider, "es") == (2, 2)
    provider.entries.append(UniverseEntry("CCC.MC", "C", 1e8))
    assert load_universe(session, provider, "es") == (1, 3)
    assert count(session, UniverseMember, universe="es") == 3


def test_actualizar_fundamentales(session, provider):
    load_universe(session, provider, "es")
    inst = session.scalar(select(UniverseMember)).instrument_id
    from app.models import Instrument

    instrument = session.get(Instrument, inst)
    status, saved, _ = update_fundamentals(session, provider, instrument, today=HOY)
    assert status == IngestionStatus.OK and saved == 3
    assert instrument.sector == "Technology"
    assert session.get(CompanyProfile, inst).employees == 50
    snap = session.get(MarketSnapshot, (inst, HOY, "fake"))
    assert snap.analyst_count == 3 and float(snap.target_mean) == 12

    # Volver a cargar el mismo día actualiza (no duplica) y recoge correcciones de la fuente.
    provider.revenue = 105.0
    update_fundamentals(session, provider, instrument, today=HOY)
    assert count(session, FinancialItem, instrument_id=inst) == 3
    revenue = session.scalar(
        select(FinancialItem.value).where(
            FinancialItem.instrument_id == inst,
            FinancialItem.item == "Total Revenue",
            FinancialItem.period_end == date(2025, 12, 31),
        )
    )
    assert float(revenue) == 105


def test_un_error_queda_registrado(session, provider):
    load_universe(session, provider, "es")
    from app.models import Instrument, PriceIngestion

    instrument = session.scalars(select(Instrument).where(Instrument.ticker == "AAA.MC")).one()
    provider.fail = True
    status, saved, message = update_fundamentals(session, provider, instrument, today=HOY)
    assert status == IngestionStatus.ERROR and "sin conexión" in message
    log = session.scalars(
        select(PriceIngestion).where(PriceIngestion.instrument_id == instrument.id)
    ).one()
    assert log.kind == "fundamentals"
