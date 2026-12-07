from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import (
    Instrument,
    InstrumentType,
    Portfolio,
    TargetAllocation,
    Transaction,
    TransactionType,
    User,
)


def crear_datos(session):
    user = User(name="Pol")
    fondo = Instrument(
        type=InstrumentType.FUND, isin="IE00B03HD191", ticker="FONDO", name="Fondo de prueba"
    )
    cartera = Portfolio(user=user, name="MyInvestor", broker="MyInvestor")
    session.add_all([user, fondo, cartera])
    session.flush()
    return user, fondo, cartera


def test_guardar_operacion_y_reparto(session):
    _, fondo, cartera = crear_datos(session)
    cartera.transactions.append(
        Transaction(
            instrument=fondo,
            type=TransactionType.BUY,
            date=date(2026, 12, 1),
            quantity=Decimal("10"),
            price=Decimal("35.50"),
        )
    )
    cartera.target_allocations.append(
        TargetAllocation(instrument_id=fondo.id, percent=Decimal("70"))
    )
    session.flush()

    assert cartera.transactions[0].fees == Decimal("0")
    assert cartera.target_allocations[0].percent == Decimal("70")


def test_no_se_permiten_cantidades_negativas(session):
    _, fondo, cartera = crear_datos(session)
    session.add(
        Transaction(
            portfolio=cartera,
            instrument=fondo,
            type=TransactionType.BUY,
            date=date(2026, 12, 1),
            quantity=Decimal("-1"),
            price=Decimal("10"),
        )
    )
    with pytest.raises(IntegrityError):
        session.flush()


def test_isin_debe_tener_12_caracteres(session):
    session.add(Instrument(type=InstrumentType.STOCK, isin="ES123", ticker="X", name="Mal ISIN"))
    with pytest.raises(IntegrityError):
        session.flush()
