"""API de los filtros guardados del buscador de empresas."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select

from app import screens
from app.api.deps import CurrentUser, SessionDep
from app.models import SavedScreen

router = APIRouter(prefix="/api/screens", tags=["filtros"])


class Rule(BaseModel):
    field: str
    op: str
    value: float | str | None

    @field_validator("field")
    @classmethod
    def _field(cls, v: str) -> str:
        if not screens.valid_field(v):
            raise ValueError(f"Campo desconocido: {v}")
        return v

    @field_validator("op")
    @classmethod
    def _op(cls, v: str) -> str:
        if v not in screens.OPS:
            raise ValueError(f"Operación desconocida: {v}")
        return v


class ScreenIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    universe: str = Field(pattern="^(es|eu|us|mine)$")
    rules: list[Rule] = Field(min_length=1, max_length=20)
    alert: bool = True


def _out(s: SavedScreen) -> dict:
    return {"id": s.id, "name": s.name, "universe": s.universe, "rules": s.rules,
            "alert": s.alert, "created_at": s.created_at}  # fmt: skip


@router.get("")
def list_screens(session: SessionDep, user: CurrentUser) -> list[dict]:
    rows = session.scalars(
        select(SavedScreen).where(SavedScreen.user_id == user.id).order_by(SavedScreen.created_at)
    )
    return [_out(s) for s in rows]


@router.post("", status_code=201)
def create(body: ScreenIn, session: SessionDep, user: CurrentUser) -> dict:
    s = SavedScreen(user_id=user.id, name=body.name, universe=body.universe,
                    rules=[r.model_dump() for r in body.rules], alert=body.alert)  # fmt: skip
    session.add(s)
    session.commit()
    session.refresh(s)
    return _out(s)


@router.put("/{screen_id}")
def update(screen_id: int, body: ScreenIn, session: SessionDep, user: CurrentUser) -> dict:
    s = session.get(SavedScreen, screen_id)
    if s is None or s.user_id != user.id:
        raise HTTPException(404, "Filtro no encontrado")
    changed = s.rules != [r.model_dump() for r in body.rules] or s.universe != body.universe
    s.name, s.universe, s.alert = body.name, body.universe, body.alert
    s.rules = [r.model_dump() for r in body.rules]
    if changed:  # con reglas nuevas, se empieza de cero (no avisar de todas las que ya cumplen)
        s.matches = None
    session.commit()
    return _out(s)


@router.delete("/{screen_id}", status_code=204)
def delete(screen_id: int, session: SessionDep, user: CurrentUser) -> None:
    s = session.get(SavedScreen, screen_id)
    if s is None or s.user_id != user.id:
        raise HTTPException(404, "Filtro no encontrado")
    session.delete(s)
    session.commit()
