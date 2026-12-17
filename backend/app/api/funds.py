"""API de fondos y ETFs."""

from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.analysis.service import clear_cache
from app.api.deps import SessionDep
from app.funds import ingestion, service
from app.funds.catalog import CATEGORIES, CATEGORY_GROUPS
from app.market_data.yahoo import YahooProvider
from app.models import FundProfile

router = APIRouter(prefix="/api/funds", tags=["fondos"])


class ExpenseRatioIn(BaseModel):
    value: Decimal = Field(ge=0, le=5, description="Comisión anual (TER) en %")
    source: str = Field(min_length=3, max_length=200, description="De dónde sale el dato")


@router.get("")
def list_funds(session: SessionDep) -> list[dict]:
    return service.list_funds(session)


@router.get("/categories")
def categories() -> dict:
    return {k: label for k, (label, _) in CATEGORIES.items()}


@router.get("/category-groups")
def category_groups() -> dict:
    return {g: {c: CATEGORIES[c][0] for c in cats} for g, cats in CATEGORY_GROUPS.items()}


class AddFundIn(BaseModel):
    isin: str = Field(pattern=r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$", description="ISIN del fondo o ETF")
    category: str
    index_name: str | None = Field(default=None, max_length=120)


@router.post("", status_code=201)
def add_fund(body: AddFundIn, session: SessionDep) -> dict:
    """Añadir cualquier fondo o ETF por su ISIN (se descargan su ficha y sus precios)."""
    if body.category not in CATEGORIES:
        raise HTTPException(422, "Categoría desconocida")
    try:
        inst = ingestion.add_fund(
            session, YahooProvider(), body.isin, body.category, body.index_name
        )
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    clear_cache()
    return {"id": inst.id, "name": inst.name}


@router.get("/compare")
def compare(session: SessionDep, ids: str = Query(description="ids separados por comas")):
    """Evolución conjunta (base 100) y correlaciones de varios fondos."""
    try:
        id_list = [int(x) for x in ids.split(",") if x.strip()][:8]
    except ValueError as e:
        raise HTTPException(422, "ids no válidos") from e
    return service.compare(session, id_list)


class ExplainIn(BaseModel):
    ids: list[int] = Field(min_length=2, max_length=4)


@router.post("/explain")
def explain(body: ExplainIn, session: SessionDep) -> dict:
    """La IA local explica en sencillo en qué se diferencian 2-4 fondos (con sus datos reales)."""
    from app.funds import valuation
    from app.funds.explain import explain as run
    from app.news.llm import LLMUnavailable, OllamaClient

    rows = {r["id"]: r for r in service.list_funds(session)}
    funds = [rows[i] for i in body.ids if i in rows]
    if len(funds) < 2:
        raise HTTPException(404, "Elige al menos dos fondos")
    comp = service.compare(session, [f["id"] for f in funds])
    names = {f["id"]: f["name"] for f in funds}
    corr = {
        (names[a], names[b]): comp["correlation"].get(f"{a}-{b}")
        for i, a in enumerate(names)
        for b in list(names)[i + 1 :]
    }
    try:
        text = run(funds, valuation.latest(session), corr, OllamaClient(timeout=240))
    except LLMUnavailable as e:
        raise HTTPException(
            503, "La explicación usa la IA de tu ordenador (Ollama) y no está en marcha"
        ) from e
    return {"text": text}


@router.get("/{instrument_id}/sheet")
def sheet(instrument_id: int, session: SessionDep) -> dict:
    """Ficha del fondo: en qué invierte, si está barato o caro, coste y composición."""
    data = service.fund_sheet(session, instrument_id)
    if data is None:
        raise HTTPException(404, "Fondo no encontrado")
    return data


@router.get("/{instrument_id}")
def fund(instrument_id: int, session: SessionDep) -> dict:
    detail = service.fund_detail(session, instrument_id)
    if detail is None:
        raise HTTPException(404, "Fondo no encontrado")
    return detail


@router.put("/{instrument_id}/expense-ratio")
def set_expense_ratio(instrument_id: int, body: ExpenseRatioIn, session: SessionDep) -> dict:
    """Guardar la comisión copiada del folleto (KID) del fondo. No se sobrescribe al actualizar."""
    profile = session.get(FundProfile, instrument_id)
    if profile is None:
        raise HTTPException(404, "Fondo no encontrado")
    profile.expense_ratio = body.value
    profile.expense_ratio_source = body.source.strip()
    session.commit()
    clear_cache()
    return {
        "expense_ratio": float(body.value),
        "expense_ratio_source": profile.expense_ratio_source,
    }
