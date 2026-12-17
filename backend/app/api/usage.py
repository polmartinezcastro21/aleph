"""Qué secciones se usan (contador privado, solo en este PC)."""

from datetime import date, timedelta

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.api.deps import CurrentUser, SessionDep
from app.models import PageVisit

router = APIRouter(prefix="/api/usage", tags=["uso"])


class VisitIn(BaseModel):
    page: str = Field(pattern=r"^[a-z_]{1,40}$")


@router.post("", status_code=204)
def visit(body: VisitIn, session: SessionDep, user: CurrentUser) -> None:
    stmt = insert(PageVisit).values(user_id=user.id, page=body.page, date=date.today(), count=1)
    session.execute(
        stmt.on_conflict_do_update(
            index_elements=["user_id", "page", "date"], set_={"count": PageVisit.count + 1}
        )
    )
    session.commit()


@router.get("")
def summary(session: SessionDep, user: CurrentUser, days: int = 30) -> list[dict]:
    """Veces que se ha abierto cada sección en los últimos `days` días, de más a menos."""
    since = date.today() - timedelta(days=days)
    rows = session.execute(
        select(PageVisit.page, func.sum(PageVisit.count), func.count(func.distinct(PageVisit.date)))
        .where(PageVisit.user_id == user.id, PageVisit.date >= since)
        .group_by(PageVisit.page)
        .order_by(func.sum(PageVisit.count).desc())
    ).all()
    return [{"page": p, "visits": int(n), "days": int(d)} for p, n, d in rows]
