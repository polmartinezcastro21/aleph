# ruff: noqa: E501 - datos de prueba más legibles en una línea
from datetime import date
from decimal import Decimal

from app import wealth
from app.models import CashMovement, CategoryKind, ExpenseCategory, User, WealthItem, WealthSnapshot


def item(kind, value):
    return WealthItem(kind=kind, name=kind, value=Decimal(value))


def test_totales():
    t = wealth.totals(
        10_000, [item("cuenta", 6000), item("inmueble", 200_000), item("hipoteca", 120_000)]
    )
    assert (t.cash, t.other_assets, t.debts) == (6000, 200_000, 120_000)
    assert t.assets == 216_000 and t.net == 96_000


def test_frases():
    t = wealth.totals(10_000, [item("cuenta", 3000), item("prestamo", 2000)])
    notes = [n["text"] for n in wealth.notes(t, 1500)]
    assert notes[0].startswith("Tu liquidez cubre 2.0 meses")
    assert "Tus deudas son el 15%" in notes[1] and "77%" in notes[2]


def test_resumen_con_gastos_y_foto_diaria(session):
    user = User(name="Ana", email="ana@example.com")
    session.add(user)
    session.flush()
    cat = ExpenseCategory(user_id=user.id, name="Súper", kind=CategoryKind.EXPENSE)
    session.add(cat)
    session.flush()
    for i, d in enumerate([date(2026, 7, 1), date(2026, 9, 1), date(2026, 12, 1)]):
        session.add(
            CashMovement(
                user_id=user.id,
                date=d,
                description="compra",
                amount=Decimal(-600),
                category_id=cat.id,
                fingerprint=f"f{i}",
            )
        )
    session.add_all([WealthItem(user_id=user.id, kind="cuenta", name="Banco", value=Decimal(3000)),
                     WealthItem(user_id=user.id, kind="tarjeta", name="Visa", value=Decimal(500))])  # fmt: skip
    session.flush()
    o = wealth.overview(session, user, date(2026, 12, 12))
    assert o["totals"]["net"] == 2500 and o["totals"]["investments"] == 0
    assert round(o["monthly_spending"]) == round(1800 / (164 / 30.4))
    assert o["history"] == [{"time": "2026-12-12", "value": 2500.0}]
    wealth.overview(session, user, date(2026, 12, 12))  # el mismo día no repite la foto
    assert session.query(WealthSnapshot).count() == 1
