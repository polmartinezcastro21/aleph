"""API de los avisos en el móvil (ntfy)."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app import notify
from app.api.deps import CurrentUser, SessionDep
from app.config import settings

router = APIRouter(prefix="/api/notify", tags=["avisos"])


def _out(user) -> dict:
    topic = user.notify_topic
    server = settings.ntfy_server.rstrip("/")
    return {
        "enabled": topic is not None,
        "topic": topic,
        "server": server,
        "url": f"{server}/{topic}" if topic else None,
        "min_severity": user.notify_min_severity,
    }


@router.get("")
def status(user: CurrentUser) -> dict:
    return _out(user)


@router.post("/enable")
def enable(session: SessionDep, user: CurrentUser) -> dict:
    if user.notify_topic is None:
        user.notify_topic = notify.new_topic()
        session.commit()
    return _out(user)


@router.post("/disable")
def disable(session: SessionDep, user: CurrentUser) -> dict:
    user.notify_topic = None
    session.commit()
    return _out(user)


class Prefs(BaseModel):
    min_severity: str = Field(pattern="^(info|aviso|grave)$")


@router.put("")
def update(body: Prefs, session: SessionDep, user: CurrentUser) -> dict:
    user.notify_min_severity = body.min_severity
    session.commit()
    return _out(user)


@router.post("/test")
def test(user: CurrentUser) -> dict:
    if user.notify_topic is None:
        raise HTTPException(409, "Primero activa los avisos")
    try:
        notify.send(user.notify_topic, "Aleph funciona en tu móvil 🎉",
                    "Así te llegarán las alertas importantes.", "info")  # fmt: skip
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"No se ha podido enviar: {e}") from e
    return {"sent": True}
