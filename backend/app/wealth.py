# ruff: noqa: E501 - frases largas en español, más claras en una línea
"""Patrimonio total: lo que tienes menos lo que debes.

- Inversiones: el valor de hoy de tus carteras reales (automático).
- Lo demás lo apuntas tú y lo actualizas cuando quieras: cuentas y depósitos, casa, coche…
  y deudas (hipoteca, préstamos, tarjetas).

Cada vez que se mira (y cada día con la actualización) se guarda una foto para ver la evolución.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import (
    CashMovement,
    CategoryKind,
    ExpenseCategory,
    Portfolio,
    PortfolioKind,
    User,
    WealthItem,
    WealthSnapshot,
)

# tipo -> (nombre, es deuda, es liquidez)
KINDS: dict[str, tuple[str, bool, bool]] = {
    "cuenta": ("Cuenta o depósito", False, True),
    "efectivo": ("Efectivo", False, True),
    "inmueble": ("Vivienda o inmueble", False, False),
    "vehiculo": ("Vehículo", False, False),
    "plan_pensiones": ("Plan de pensiones", False, False),
    "otro_activo": ("Otro bien", False, False),
    "hipoteca": ("Hipoteca", True, False),
    "prestamo": ("Préstamo", True, False),
    "tarjeta": ("Tarjeta de crédito", True, False),
    "otra_deuda": ("Otra deuda", True, False),
}


@dataclass
class Totals:
    investments: float
    cash: float  # liquidez (cuentas y efectivo)
    other_assets: float
    debts: float

    @property
    def assets(self) -> float:
        return self.investments + self.cash + self.other_assets

    @property
    def net(self) -> float:
        return self.assets - self.debts


def investments_value(session: Session, user: User) -> float:
    """Valor de hoy de las carteras reales, en euros."""
    from app.market_data.fx import latest_rates
    from app.portfolio import service

    rates = latest_rates(session)
    total = 0.0
    for p in session.scalars(
        select(Portfolio).where(Portfolio.user_id == user.id, Portfolio.kind == PortfolioKind.REAL)
    ):
        for pos in service.summary(session, p).positions:
            if pos.quantity > 1e-9:
                total += pos.market_value * rates.get(
                    (pos.instrument.currency or "EUR").upper(), 1.0
                )
    return total


def totals(investments: float, items: list[WealthItem]) -> Totals:
    t = Totals(investments, 0.0, 0.0, 0.0)
    for i in items:
        _, debt, liquid = KINDS.get(i.kind, ("", False, False))
        v = float(i.value)
        if debt:
            t.debts += v
        elif liquid:
            t.cash += v
        else:
            t.other_assets += v
    return t


def monthly_spending(session: Session, user: User, today: date) -> float | None:
    """Gasto medio al mes de los últimos 6 meses (con los movimientos del banco)."""
    since = today - timedelta(days=182)
    spent, first = session.execute(
        select(func.sum(CashMovement.amount), func.min(CashMovement.date))
        .join(ExpenseCategory, CashMovement.category_id == ExpenseCategory.id)
        .where(
            CashMovement.user_id == user.id,
            CashMovement.date >= since,
            CashMovement.amount < 0,
            ExpenseCategory.kind == CategoryKind.EXPENSE,
        )
    ).one()
    if not spent or not first:
        return None
    months = max((today - first).days / 30.4, 1)
    return abs(float(spent)) / months


def notes(t: Totals, spending: float | None) -> list[dict]:
    out = []
    if spending:
        months = t.cash / spending
        out.append({
            "tone": "good" if 3 <= months <= 12 else "warn",
            "text": f"Tu liquidez cubre {months:.1f} meses de gastos. "
            + ("Lo habitual es tener entre 3 y 6 meses como colchón para imprevistos." if months < 3
               else "Bien: es un buen colchón para imprevistos." if months <= 12
               else "Es mucho dinero parado: lo que pase de un colchón de 6-12 meses podría estar invertido."),
        })  # fmt: skip
    if t.assets > 0 and t.debts > 0:
        ratio = t.debts / t.assets
        out.append(
            {
                "tone": "good" if ratio < 0.3 else "warn" if ratio < 0.6 else "bad",
                "text": f"Tus deudas son el {ratio:.0%} de lo que tienes.",
            }
        )
    if t.assets > 0:
        share = t.investments / t.assets
        out.append(
            {
                "tone": "neutral",
                "text": f"El {share:.0%} de tu patrimonio está invertido en bolsa y fondos.",
            }
        )
    return out


def snapshot(session: Session, user: User, t: Totals, today: date) -> None:
    stmt = insert(WealthSnapshot).values(
        user_id=user.id, date=today, investments=round(t.investments, 2),
        assets=round(t.cash + t.other_assets, 2), debts=round(t.debts, 2),
    )  # fmt: skip
    session.execute(
        stmt.on_conflict_do_update(
            index_elements=["user_id", "date"],
            set_={
                "investments": stmt.excluded.investments,
                "assets": stmt.excluded.assets,
                "debts": stmt.excluded.debts,
            },
        )
    )
    session.commit()


def overview(session: Session, user: User, today: date | None = None) -> dict:
    today = today or date.today()
    items = list(
        session.scalars(
            select(WealthItem)
            .where(WealthItem.user_id == user.id)
            .order_by(WealthItem.kind, WealthItem.name)
        )
    )
    t = totals(investments_value(session, user), items)
    had = session.scalar(select(func.count()).where(WealthSnapshot.user_id == user.id))
    if t.assets or t.debts or had:  # si se borra todo, la foto de hoy vuelve a cero
        snapshot(session, user, t, today)
    history = session.scalars(
        select(WealthSnapshot)
        .where(WealthSnapshot.user_id == user.id)
        .order_by(WealthSnapshot.date)
    ).all()
    spending = monthly_spending(session, user, today)
    return {
        "kinds": {k: {"label": v[0], "debt": v[1], "liquid": v[2]} for k, v in KINDS.items()},
        "items": [
            {
                "id": i.id,
                "kind": i.kind,
                "name": i.name,
                "value": float(i.value),
                "note": i.note,
                "updated_at": i.updated_at,
            }
            for i in items
        ],
        "totals": {
            "investments": t.investments,
            "cash": t.cash,
            "other_assets": t.other_assets,
            "debts": t.debts,
            "assets": t.assets,
            "net": t.net,
        },  # fmt: skip
        "monthly_spending": spending,
        "notes": notes(t, spending),
        "history": [
            {"time": h.date.isoformat(), "value": float(h.investments + h.assets - h.debts)}
            for h in history
        ],
    }
