"""Une la clasificación y los resúmenes de gastos con la base de datos."""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.expenses.bank import BankRow
from app.expenses.classify import (
    DEFAULT_CATEGORIES,
    CategoryInfo,
    Rule,
    classify,
    merchant_key,
)
from app.expenses.stats import Mov
from app.models import CashMovement, CategoryKind, CategoryRule, ExpenseCategory
from app.news.llm import OllamaClient

AUTO = ("rule", "keyword", "ai", None)  # categorías que no ha elegido el usuario


def ensure_categories(session: Session, user_id: int) -> list[ExpenseCategory]:
    """La primera vez, crea las categorías iniciales."""
    cats = list(
        session.scalars(
            select(ExpenseCategory)
            .where(ExpenseCategory.user_id == user_id)
            .order_by(ExpenseCategory.kind, ExpenseCategory.name)
        )
    )
    if cats:
        return cats
    for name, kind, _ in DEFAULT_CATEGORIES:
        session.add(ExpenseCategory(user_id=user_id, name=name, kind=kind))
    session.flush()
    return ensure_categories(session, user_id)


def _infos(cats: list[ExpenseCategory]) -> list[CategoryInfo]:
    return [CategoryInfo(c.id, c.name, c.kind) for c in cats]


def _rules(session: Session, user_id: int) -> list[Rule]:
    rows = session.scalars(select(CategoryRule).where(CategoryRule.user_id == user_id))
    return [Rule(r.pattern, r.category_id) for r in rows]


@dataclass
class ImportResult:
    created: int
    duplicates: int
    categorized: int


def import_movements(
    session: Session, user_id: int, rows: list[BankRow], account: str | None
) -> ImportResult:
    infos = _infos(ensure_categories(session, user_id))
    rules = _rules(session, user_id)
    values = []
    for r in rows:
        cat_id, source = classify(r.description, r.amount, infos, rules)
        values.append(
            {
                "user_id": user_id,
                "date": r.date,
                "description": r.description[:1000],
                "amount": r.amount,
                "account": account,
                "category_id": cat_id,
                "categorized_by": source,
                "fingerprint": r.fingerprint,
            }
        )
    created = categorized = 0
    for start in range(0, len(values), 2000):  # por bloques (límite de parámetros de PostgreSQL)
        stmt = (
            insert(CashMovement)
            .values(values[start : start + 2000])
            .on_conflict_do_nothing(constraint="movement_once")
            .returning(CashMovement.id, CashMovement.category_id)
        )
        saved = session.execute(stmt).all()  # solo lo nuevo (los repetidos no vuelven)
        created += len(saved)
        categorized += sum(1 for _, cat in saved if cat is not None)
    return ImportResult(created, len(values) - created, categorized)


def recategorize(
    session: Session, user_id: int, movement: CashMovement, category_id: int | None, remember: bool
) -> int:
    """Cambia la categoría de un movimiento. Con `remember`, crea una regla y la aplica a los
    movimientos parecidos que no haya elegido el usuario. Devuelve cuántos más ha cambiado."""
    movement.category_id = category_id
    movement.categorized_by = "user" if category_id else None
    if not remember or category_id is None:
        return 0
    pattern = merchant_key(movement.description)
    if not pattern:
        return 0
    rule = session.scalar(
        select(CategoryRule).where(
            CategoryRule.user_id == user_id, CategoryRule.pattern == pattern
        )
    )
    if rule:
        rule.category_id = category_id
    else:
        session.add(CategoryRule(user_id=user_id, pattern=pattern, category_id=category_id))
    session.flush()
    cats = _infos(ensure_categories(session, user_id))
    rules = _rules(session, user_id)
    changed = 0
    others = session.scalars(
        select(CashMovement).where(
            CashMovement.user_id == user_id,
            CashMovement.id != movement.id,
            CashMovement.categorized_by.is_(None) | CashMovement.categorized_by.in_(AUTO[:3]),
        )
    )
    for m in others:
        new_id, source = classify(m.description, float(m.amount), cats, rules)
        if source == "rule" and new_id != m.category_id:
            m.category_id, m.categorized_by = new_id, "rule"
            changed += 1
    return changed


def load_movs(session: Session, user_id: int, since: date | None = None) -> list[Mov]:
    q = (
        select(CashMovement.date, CashMovement.amount, CashMovement.category_id,
               ExpenseCategory.kind, CashMovement.description)
        .outerjoin(ExpenseCategory, CashMovement.category_id == ExpenseCategory.id)
        .where(CashMovement.user_id == user_id)
    )  # fmt: skip
    if since:
        q = q.where(CashMovement.date >= since)
    rows = session.execute(q)
    return [Mov(d, float(a), c, k, merchant_key(desc, 2)) for d, a, c, k, desc in rows]


# ---------- IA local para lo que no se ha podido clasificar ----------

AI_PROMPT = """Clasificas movimientos de una cuenta bancaria española en categorías de gasto \
personal. Para cada movimiento numerado, responde con:
- i: el número del movimiento.
- category: el nombre exacto de una de las categorías permitidas, o "ninguna" si no está claro.
Los gastos (importe negativo) solo pueden ir a: {expenses}.
Los ingresos (importe positivo) solo pueden ir a: {incomes}.
Las transferencias a cuentas de inversión o a otras cuentas propias van a: {transfers}.
Si el concepto no deja claro qué es (p. ej. una transferencia a una persona), responde "ninguna".
Responde solo con el JSON pedido."""


def classify_with_ai(
    session: Session, user_id: int, client: OllamaClient | None = None, limit: int = 60
) -> tuple[int, int]:
    """Pasa por la IA local los movimientos sin categoría. Devuelve (clasificados, pendientes)."""
    client = client or OllamaClient()
    cats = ensure_categories(session, user_id)
    pending = list(
        session.scalars(
            select(CashMovement)
            .where(CashMovement.user_id == user_id, CashMovement.category_id.is_(None))
            .order_by(CashMovement.date.desc())
            .limit(limit)
        )
    )
    if not pending:
        return 0, 0
    names = {c.name: c for c in cats}
    by_kind = {k: [c.name for c in cats if c.kind == k] for k in CategoryKind}
    system = AI_PROMPT.format(
        expenses=", ".join(by_kind[CategoryKind.EXPENSE]),
        incomes=", ".join(by_kind[CategoryKind.INCOME]),
        transfers=", ".join(by_kind[CategoryKind.TRANSFER]),
    )
    schema = {
        "type": "object",
        "properties": {
            "items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "i": {"type": "integer"},
                        "category": {"type": "string", "enum": [*names, "ninguna"]},
                    },
                    "required": ["i", "category"],
                },
            }
        },
        "required": ["items"],
    }
    classified = 0
    for start in range(0, len(pending), 20):  # de 20 en 20: el modelo se lía menos
        batch = pending[start : start + 20]
        user = "\n".join(
            f"{i}. {m.description} | {float(m.amount):+.2f} €" for i, m in enumerate(batch, 1)
        )
        data = client.chat_json(system, user, schema)
        for item in data.get("items", []):
            idx, name = item.get("i"), item.get("category")
            if not isinstance(idx, int) or not 1 <= idx <= len(batch) or name not in names:
                continue
            m, cat = batch[idx - 1], names[name]
            amount = float(m.amount)
            fits = (
                cat.kind == CategoryKind.TRANSFER
                or (cat.kind == CategoryKind.EXPENSE and amount < 0)
                or (cat.kind == CategoryKind.INCOME and amount > 0)
            )
            if fits:
                m.category_id, m.categorized_by = cat.id, "ai"
                classified += 1
    remaining = session.scalar(
        select(func.count())
        .select_from(CashMovement)
        .where(CashMovement.user_id == user_id, CashMovement.category_id.is_(None))
    )
    return classified, remaining or 0
