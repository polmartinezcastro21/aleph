"""API del Inicio («¿cómo voy?»)."""

from fastapi import APIRouter

from app import home
from app.api.deps import CurrentUser, SessionDep

router = APIRouter(prefix="/api/home", tags=["inicio"])


@router.get("")
def status(session: SessionDep, user: CurrentUser) -> dict:
    return home.status(session, user)
