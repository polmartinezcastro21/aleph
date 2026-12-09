"""API de alertas y de la lista de seguimiento."""

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select, update

from app.alerts import engine
from app.api.deps import CurrentUser, SessionDep
from app.models import Alert, Instrument, WatchlistItem

router = APIRouter(prefix="/api", tags=["alertas"])


class ReadIn(BaseModel):
    ids: list[int] | None = None  # None = marcar todas como leídas


@router.get("/alerts")
def list_alerts(session: SessionDep, user: CurrentUser, limit: int = 200) -> list[dict]:
    rows = session.execute(
        select(Alert, Instrument.name, Instrument.type)
        .outerjoin(Instrument, Instrument.id == Alert.instrument_id)
        .where(Alert.user_id == user.id)
        .order_by(Alert.created_at.desc(), Alert.id.desc())
        .limit(limit)
    ).all()
    return [
        {
            "id": a.id,
            "kind": a.kind,
            "severity": a.severity,
            "title": a.title,
            "detail": a.detail,
            "instrument_id": a.instrument_id,
            "instrument_name": name,
            "instrument_type": t,
            "created_at": a.created_at,
            "read": a.read_at is not None,
        }
        for a, name, t in rows
    ]


@router.get("/alerts/unread")
def unread_count(session: SessionDep, user: CurrentUser) -> dict:
    n = session.scalar(
        select(func.count()).where(Alert.user_id == user.id, Alert.read_at.is_(None))
    )
    return {"unread": n}


@router.post("/alerts/read")
def mark_read(body: ReadIn, session: SessionDep, user: CurrentUser) -> dict:
    stmt = (
        update(Alert)
        .where(Alert.user_id == user.id, Alert.read_at.is_(None))
        .values(read_at=datetime.now(UTC))
    )
    if body.ids is not None:
        stmt = stmt.where(Alert.id.in_(body.ids))
    n = session.execute(stmt).rowcount
    session.commit()
    return {"marked": n}


@router.post("/alerts/check")
def check_now(session: SessionDep, user: CurrentUser) -> dict:
    """Revisar ahora (normalmente lo hace la actualización diaria)."""
    return {"new": engine.generate(session, user)}


@router.get("/watchlist")
def watchlist(session: SessionDep, user: CurrentUser) -> list[int]:
    return list(
        session.scalars(select(WatchlistItem.instrument_id).where(WatchlistItem.user_id == user.id))
    )


@router.put("/watchlist/{instrument_id}", status_code=204)
def follow(instrument_id: int, session: SessionDep, user: CurrentUser) -> None:
    if session.get(Instrument, instrument_id) is None:
        raise HTTPException(404, "Instrumento no encontrado")
    if session.get(WatchlistItem, (user.id, instrument_id)) is None:
        session.add(WatchlistItem(user_id=user.id, instrument_id=instrument_id))
        session.commit()


@router.delete("/watchlist/{instrument_id}", status_code=204)
def unfollow(instrument_id: int, session: SessionDep, user: CurrentUser) -> None:
    item = session.get(WatchlistItem, (user.id, instrument_id))
    if item is not None:
        session.delete(item)
        session.commit()
