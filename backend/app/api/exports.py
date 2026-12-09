"""API del Excel: descargarlo y mantener al día el archivo del ordenador."""

import io
import logging
from datetime import date, datetime

from fastapi import APIRouter, BackgroundTasks, HTTPException, Response

from app.api.deps import CurrentUser, SessionDep
from app.config import settings
from app.db import SessionLocal
from app.exports import excel
from app.models import User

router = APIRouter(prefix="/api/export", tags=["exportar"])
log = logging.getLogger(__name__)


def _write_for(user_id: int) -> None:
    """Rehace el Excel del ordenador (en segundo plano, con su propia sesión)."""
    with SessionLocal() as session:
        user = session.get(User, user_id)
        if user is None:
            return
        try:
            excel.export(session, user)
        except PermissionError:
            log.warning("El Excel está abierto: se actualizará la próxima vez")


def refresh_later(tasks: BackgroundTasks, user: User) -> None:
    """Después de un cambio, el Excel se rehace sin hacer esperar a la web."""
    if not settings.demo_mode:
        tasks.add_task(_write_for, user.id)


@router.get("/excel")
def download_excel(session: SessionDep, user: CurrentUser) -> Response:
    buf = io.BytesIO()
    excel.build(session, user).save(buf)
    name = f"cartera-{date.today():%Y-%m-%d}.xlsx"
    return Response(
        buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@router.get("/excel/status")
def excel_status() -> dict:
    if settings.demo_mode:
        return {"enabled": False}
    path = excel.excel_path()
    updated = datetime.fromtimestamp(path.stat().st_mtime) if path.exists() else None
    return {"enabled": True, "path": str(path), "updated_at": updated}


@router.post("/excel/refresh")
def refresh_excel(session: SessionDep, user: CurrentUser) -> dict:
    if settings.demo_mode:
        raise HTTPException(404, "En la demo no se guarda ningún archivo")
    try:
        path = excel.export(session, user)
    except PermissionError as e:
        raise HTTPException(409, "El Excel está abierto: ciérralo y vuelve a intentarlo") from e
    return {"path": str(path)}
