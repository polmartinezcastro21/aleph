"""API del panel macro."""

from fastapi import APIRouter

from app.api.deps import SessionDep
from app.macro import service

router = APIRouter(prefix="/api/macro", tags=["macro"])


@router.get("")
def panel(session: SessionDep) -> dict:
    return service.panel(session)


@router.post("/refresh")
def refresh(session: SessionDep) -> dict:
    """Descarga los datos nuevos (la primera vez, 10 años: tarda unos segundos)."""
    result = service.update(session, progress=lambda _: None)
    return {"updated": {k: v for k, v in result.items() if isinstance(v, int)},
            "errors": {k: v for k, v in result.items() if isinstance(v, str)}}  # fmt: skip
