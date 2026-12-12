"""API del gestor de gastos."""

import json
from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, SessionDep
from app.api.exports import refresh_later
from app.expenses import service, stats
from app.expenses.bank import BANK_LABELS, fingerprint, parse_bank
from app.expenses.classify import merchant_key
from app.importers.reader import UnreadableFile, read_table
from app.models import CashMovement, CategoryKind, CategoryRule, ExpenseCategory
from app.news.llm import LLMUnavailable

router = APIRouter(prefix="/api/expenses", tags=["gastos"])

MAX_BYTES = 5 * 1024 * 1024


# ---------- Esquemas ----------


class CategoryOut(BaseModel):
    id: int
    name: str
    kind: CategoryKind
    monthly_budget: float | None


class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    kind: CategoryKind = CategoryKind.EXPENSE
    monthly_budget: Decimal | None = Field(default=None, ge=0)


class CategoryPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    monthly_budget: Decimal | None = Field(default=None, ge=0)
    clear_budget: bool = False


class MovementOut(BaseModel):
    id: int
    date: date
    description: str
    amount: float
    account: str | None
    category_id: int | None
    categorized_by: str | None


class MovementIn(BaseModel):
    date: date
    description: str = Field(min_length=1, max_length=500)
    amount: Decimal  # negativo = gasto
    category_id: int | None = None


class MovementPatch(BaseModel):
    category_id: int | None
    remember: bool = True  # aplicar también a los movimientos parecidos


class ImportOut(BaseModel):
    needs_mapping: bool
    columns: list[str]
    mapping: dict[str, list[int]]
    field_labels: dict[str, str]
    created: int = 0
    duplicates: int = 0
    categorized: int = 0
    skipped: int = 0


class MonthOut(BaseModel):
    month: str
    income: float
    expenses: float
    invested: float
    savings: float
    savings_rate: float | None


class CategorySummary(BaseModel):
    category_id: int | None
    name: str
    kind: CategoryKind | None
    amount: float
    average: float  # media de los 3 meses anteriores
    budget: float | None


class MerchantOut(BaseModel):
    name: str
    amount: float
    count: int


class SummaryOut(BaseModel):
    month: str
    months: list[MonthOut]
    current: MonthOut
    categories: list[CategorySummary]
    merchants: list[MerchantOut]
    savings_capacity: float | None  # ahorro medio de los últimos 6 meses completos
    uncategorized: int
    total_movements: int


class RuleOut(BaseModel):
    id: int
    pattern: str
    category_id: int


# ---------- Utilidades ----------


def _category(session: SessionDep, user: CurrentUser, category_id: int) -> ExpenseCategory:
    cat = session.get(ExpenseCategory, category_id)
    if cat is None or cat.user_id != user.id:
        raise HTTPException(404, "Categoría no encontrada")
    return cat


def _movement(session: SessionDep, user: CurrentUser, movement_id: int) -> CashMovement:
    m = session.get(CashMovement, movement_id)
    if m is None or m.user_id != user.id:
        raise HTTPException(404, "Movimiento no encontrado")
    return m


def _cat_out(c: ExpenseCategory) -> CategoryOut:
    budget = float(c.monthly_budget) if c.monthly_budget is not None else None
    return CategoryOut(id=c.id, name=c.name, kind=c.kind, monthly_budget=budget)


def _mov_out(m: CashMovement) -> MovementOut:
    return MovementOut(
        id=m.id,
        date=m.date,
        description=m.description,
        amount=float(m.amount),
        account=m.account,
        category_id=m.category_id,
        categorized_by=m.categorized_by,
    )


def _month_bounds(month: str) -> tuple[date, date]:
    try:
        y, m = (int(x) for x in month.split("-"))
        start = date(y, m, 1)
    except ValueError as e:
        raise HTTPException(422, "Mes no válido (formato AAAA-MM)") from e
    end = date(y + (m == 12), m % 12 + 1, 1)
    return start, end


# ---------- Categorías y reglas ----------


@router.get("/categories")
def list_categories(session: SessionDep, user: CurrentUser) -> list[CategoryOut]:
    cats = service.ensure_categories(session, user.id)
    session.commit()
    return [_cat_out(c) for c in cats]


@router.post("/categories", status_code=201)
def create_category(body: CategoryIn, session: SessionDep, user: CurrentUser) -> CategoryOut:
    service.ensure_categories(session, user.id)
    cat = ExpenseCategory(user_id=user.id, **body.model_dump())
    session.add(cat)
    try:
        session.commit()
    except IntegrityError as e:
        session.rollback()
        raise HTTPException(409, f"Ya tienes una categoría «{body.name}»") from e
    return _cat_out(cat)


@router.patch("/categories/{category_id}")
def update_category(
    category_id: int, body: CategoryPatch, session: SessionDep, user: CurrentUser
) -> CategoryOut:
    cat = _category(session, user, category_id)
    if body.name is not None:
        cat.name = body.name
    if body.clear_budget:
        cat.monthly_budget = None
    elif body.monthly_budget is not None:
        cat.monthly_budget = body.monthly_budget
    try:
        session.commit()
    except IntegrityError as e:
        session.rollback()
        raise HTTPException(409, "Ya hay una categoría con ese nombre") from e
    return _cat_out(cat)


@router.delete("/categories/{category_id}", status_code=204)
def delete_category(category_id: int, session: SessionDep, user: CurrentUser) -> None:
    # Sus movimientos se quedan sin categoría; sus reglas se borran.
    session.delete(_category(session, user, category_id))
    session.commit()


@router.get("/rules")
def list_rules(session: SessionDep, user: CurrentUser) -> list[RuleOut]:
    rows = session.scalars(
        select(CategoryRule).where(CategoryRule.user_id == user.id).order_by(CategoryRule.pattern)
    )
    return [RuleOut(id=r.id, pattern=r.pattern, category_id=r.category_id) for r in rows]


@router.delete("/rules/{rule_id}", status_code=204)
def delete_rule(rule_id: int, session: SessionDep, user: CurrentUser) -> None:
    rule = session.get(CategoryRule, rule_id)
    if rule is None or rule.user_id != user.id:
        raise HTTPException(404, "Regla no encontrada")
    session.delete(rule)
    session.commit()


# ---------- Movimientos ----------


@router.get("/movements")
def list_movements(
    session: SessionDep,
    user: CurrentUser,
    month: str | None = None,
    category_id: int | None = None,
    uncategorized: bool = False,
    q: str | None = None,
    limit: int = 500,
) -> list[MovementOut]:
    stmt = select(CashMovement).where(CashMovement.user_id == user.id)
    if month:
        start, end = _month_bounds(month)
        stmt = stmt.where(CashMovement.date >= start, CashMovement.date < end)
    if uncategorized:
        stmt = stmt.where(CashMovement.category_id.is_(None))
    elif category_id is not None:
        stmt = stmt.where(CashMovement.category_id == category_id)
    if q:
        stmt = stmt.where(CashMovement.description.ilike(f"%{q}%"))
    stmt = stmt.order_by(CashMovement.date.desc(), CashMovement.id.desc()).limit(min(limit, 2000))
    return [_mov_out(m) for m in session.scalars(stmt)]


@router.post("/movements", status_code=201)
def create_movement(body: MovementIn, session: SessionDep, user: CurrentUser) -> MovementOut:
    """Apuntar un gasto a mano (p. ej. en efectivo)."""
    if body.category_id is not None:
        _category(session, user, body.category_id)
    count = session.scalar(
        select(func.count()).select_from(CashMovement).where(CashMovement.user_id == user.id)
    )
    m = CashMovement(
        user_id=user.id,
        date=body.date,
        description=body.description,
        amount=body.amount,
        account="Efectivo",
        category_id=body.category_id,
        categorized_by="user" if body.category_id else None,
        # Los apuntes a mano nunca son "repetidos": se numeran.
        fingerprint=fingerprint(body.date, float(body.amount), f"manual {body.description}", count),
    )
    session.add(m)
    session.commit()
    return _mov_out(m)


@router.patch("/movements/{movement_id}")
def update_movement(
    movement_id: int, body: MovementPatch, session: SessionDep, user: CurrentUser
) -> dict:
    m = _movement(session, user, movement_id)
    if body.category_id is not None:
        _category(session, user, body.category_id)
    others = service.recategorize(session, user.id, m, body.category_id, body.remember)
    session.commit()
    return {"movement": _mov_out(m), "also_changed": others, "pattern": merchant_key(m.description)}


@router.delete("/movements/{movement_id}", status_code=204)
def delete_movement(movement_id: int, session: SessionDep, user: CurrentUser) -> None:
    session.delete(_movement(session, user, movement_id))
    session.commit()


@router.post("/import")
async def import_statement(
    session: SessionDep,
    user: CurrentUser,
    tasks: BackgroundTasks,
    file: Annotated[UploadFile, File()],
    mapping: Annotated[str | None, Form()] = None,
    account: Annotated[str | None, Form(max_length=60)] = None,
) -> ImportOut:
    """Importa el extracto del banco. Los movimientos ya importados se saltan solos."""
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "El archivo es demasiado grande (máximo 5 MB)")
    try:
        table = read_table(data, file.filename or "")
    except UnreadableFile as e:
        raise HTTPException(422, str(e)) from e
    except Exception as e:
        raise HTTPException(422, "No se puede leer el archivo: ¿es un Excel o un CSV?") from e
    chosen = None
    if mapping:
        try:
            chosen = {k: [int(c) for c in v] for k, v in json.loads(mapping).items() if v}
        except (ValueError, TypeError, AttributeError) as e:
            raise HTTPException(422, "Asignación de columnas no válida") from e
    parsed = parse_bank(table, chosen)
    out = ImportOut(
        needs_mapping=bool(parsed.missing),
        columns=parsed.columns,
        mapping=parsed.mapping,
        field_labels=BANK_LABELS,
        skipped=parsed.skipped,
    )
    if parsed.missing:
        return out
    result = service.import_movements(session, user.id, parsed.rows, account or None)
    session.commit()
    refresh_later(tasks, user)
    return out.model_copy(update=result.__dict__)


@router.post("/classify-ai")
def classify_ai(session: SessionDep, user: CurrentUser) -> dict:
    """Clasifica con la IA local los movimientos que se han quedado sin categoría."""
    try:
        done, remaining = service.classify_with_ai(session, user.id)
    except LLMUnavailable as e:
        raise HTTPException(503, "La IA local (Ollama) no está en marcha") from e
    session.commit()
    return {"classified": done, "remaining": remaining}


# ---------- Resumen ----------


@router.get("/summary")
def summary(session: SessionDep, user: CurrentUser, month: str | None = None) -> SummaryOut:
    today = date.today()
    month = month or stats.month_key(today)
    _month_bounds(month)
    cats = {c.id: c for c in service.ensure_categories(session, user.id)}
    session.commit()
    last12 = [*stats.previous_months(month, 11), month]
    start, _ = _month_bounds(last12[0])
    movs = service.load_movs(session, user.id, since=start)
    totals = stats.monthly(movs)

    def month_out(key: str) -> MonthOut:
        t = totals.get(key, stats.MonthTotals(key))
        return MonthOut(
            month=key,
            income=t.income,
            expenses=t.expenses,
            invested=t.invested,
            savings=t.savings,
            savings_rate=t.savings_rate,
        )

    spent = stats.by_category(movs, month)
    average = stats.average_by_category(movs, stats.previous_months(month, 3))
    rows = []
    for cat_id in (
        set(spent)
        | {c for c, v in average.items() if v > 0}
        | {c.id for c in cats.values() if c.monthly_budget}
    ):
        cat = cats.get(cat_id) if cat_id is not None else None
        rows.append(
            CategorySummary(
                category_id=cat_id,
                name=cat.name if cat else "Sin categoría",
                kind=cat.kind if cat else None,
                amount=spent.get(cat_id, 0.0),
                average=average.get(cat_id, 0.0),
                budget=float(cat.monthly_budget) if cat and cat.monthly_budget else None,
            )
        )
    rows.sort(key=lambda r: -r.amount)

    # Capacidad de ahorro: los 6 meses completos anteriores al mes actual.
    full = stats.previous_months(stats.month_key(today), 6)
    all_totals = stats.monthly(service.load_movs(session, user.id, since=_month_bounds(full[0])[0]))
    uncategorized = session.scalar(
        select(func.count())
        .select_from(CashMovement)
        .where(CashMovement.user_id == user.id, CashMovement.category_id.is_(None))
    )
    total = session.scalar(
        select(func.count()).select_from(CashMovement).where(CashMovement.user_id == user.id)
    )
    return SummaryOut(
        month=month,
        months=[month_out(k) for k in last12],
        current=month_out(month),
        categories=rows,
        merchants=[
            MerchantOut(name=n, amount=a, count=c) for n, a, c in stats.top_merchants(movs, month)
        ],
        savings_capacity=stats.savings_capacity(all_totals, full),
        uncategorized=uncategorized or 0,
        total_movements=total or 0,
    )
