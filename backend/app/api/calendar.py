"""API del calendario: próximos resultados y dividendos, y previsión de dividendos."""

from fastapi import APIRouter

from app import agenda as cal
from app.api.deps import CurrentUser, SessionDep

router = APIRouter(prefix="/api/calendar", tags=["calendario"])


@router.get("")
def get_calendar(session: SessionDep, user: CurrentUser, days: int = 60) -> dict:
    return cal.calendar(session, user, days=min(max(days, 7), 180))
