"""API del patrimonio total."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app import wealth
from app.api.deps import CurrentUser, SessionDep
from app.models import WealthItem

router = APIRouter(prefix="/api/wealth", tags=["patrimonio"])


class ItemIn(BaseModel):
    kind: str
    name: str = Field(min_length=1, max_length=100)
    value: float = Field(ge=0, le=1e11)
    note: str | None = Field(default=None, max_length=300)


def _check(body: ItemIn) -> None:
    if body.kind not in wealth.KINDS:
        raise HTTPException(422, f"Tipo desconocido: {body.kind}")


@router.get("")
def overview(session: SessionDep, user: CurrentUser) -> dict:
    return wealth.overview(session, user)


@router.post("/items", status_code=201)
def add(body: ItemIn, session: SessionDep, user: CurrentUser) -> dict:
    _check(body)
    item = WealthItem(user_id=user.id, **body.model_dump())
    session.add(item)
    session.commit()
    return {"id": item.id}


@router.put("/items/{item_id}")
def update(item_id: int, body: ItemIn, session: SessionDep, user: CurrentUser) -> dict:
    _check(body)
    item = session.get(WealthItem, item_id)
    if item is None or item.user_id != user.id:
        raise HTTPException(404, "No encontrado")
    for k, v in body.model_dump().items():
        setattr(item, k, v)
    session.commit()
    return {"id": item.id}


@router.delete("/items/{item_id}", status_code=204)
def delete(item_id: int, session: SessionDep, user: CurrentUser) -> None:
    item = session.get(WealthItem, item_id)
    if item is None or item.user_id != user.id:
        raise HTTPException(404, "No encontrado")
    session.delete(item)
    session.commit()
