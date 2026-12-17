"""API de las estrategias en directo."""

from fastapi import APIRouter

from app import strategies
from app.api.deps import SessionDep

router = APIRouter(prefix="/api/strategies", tags=["estrategias"])


@router.get("")
def overview(session: SessionDep) -> dict:
    # Si este mes aún no han comprado (p. ej. la primera vez), compran ahora.
    strategies.rebalance_if_due(session)
    return strategies.overview(session)


@router.get("/funds")
def funds(session: SessionDep) -> list[dict]:
    """Carteras de fondos en directo (y su simulación desde 2019)."""
    from app import fund_portfolios

    fund_portfolios.rebalance_if_due(session)
    return fund_portfolios.overview(session)
