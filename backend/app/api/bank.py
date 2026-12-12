"""API de la conexión con el banco (PSD2 vía Enable Banking) y de la carpeta vigilada."""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.deps import CurrentUser, SessionDep
from app.api.exports import refresh_later
from app.api.instruments import ProviderDep
from app.bank import service
from app.bank.enable import BankError, EnableBanking
from app.config import settings
from app.models import BankConnection, ImportedFile

router = APIRouter(prefix="/api/bank", tags=["banco"])
# La vuelta desde la web del banco no lleva la sesión de Aleph: se reconoce por su "state".
public = APIRouter(prefix="/api/bank", tags=["banco"])


def get_bank() -> EnableBanking:
    try:
        return service.client()
    except BankError as e:
        raise HTTPException(409, str(e)) from e


BankDep = Annotated[EnableBanking, Depends(get_bank)]


class ConnectIn(BaseModel):
    bank: str = Field(min_length=1, max_length=120)


def _conn_out(c: BankConnection) -> dict:
    return {
        "id": c.id,
        "bank": c.bank,
        "accounts": c.accounts or [],
        "valid_until": c.valid_until,
        "expired": service.expired(c),
        "pending": c.session_id is None,
        "last_sync": c.last_sync,
        "last_error": c.last_error,
    }


@router.get("/status")
def status(session: SessionDep, user: CurrentUser) -> dict:
    conns = session.scalars(
        select(BankConnection).where(BankConnection.user_id == user.id).order_by(BankConnection.id)
    )
    files = session.scalars(
        select(ImportedFile)
        .where(ImportedFile.user_id == user.id)
        .order_by(ImportedFile.imported_at.desc())
        .limit(8)
    )
    return {
        "configured": service.configured(),
        "demo": settings.demo_mode,
        "watch_dir": str(service.watch_dir()),
        "connections": [_conn_out(c) for c in conns if c.session_id is not None],
        "files": [
            {
                "name": f.name,
                "kind": f.kind,
                "created": f.created,
                "message": f.message,
                "imported_at": f.imported_at,
            }
            for f in files
        ],  # fmt: skip
    }


@router.get("/banks")
def banks(api: BankDep) -> list[str]:
    try:
        return api.banks("ES")
    except BankError as e:
        raise HTTPException(502, str(e)) from e


@router.post("/connect")
def connect(body: ConnectIn, session: SessionDep, user: CurrentUser, api: BankDep) -> dict:
    """Devuelve la dirección de tu banco donde autorizas a Aleph a leer tus cuentas."""
    if settings.demo_mode:
        raise HTTPException(404, "En la demo no se conectan bancos")
    try:
        return {"url": service.start_connection(session, user, body.bank, api)}
    except BankError as e:
        session.rollback()
        raise HTTPException(502, str(e)) from e


@public.get("/callback")
def callback(session: SessionDep, state: str = "", code: str = "", error: str = ""):
    """Vuelta desde la web del banco: se guarda el permiso y se traen los movimientos."""
    target = settings.frontend_origin.rstrip("/") + "/#expenses"
    if error or not code or not state:
        return RedirectResponse(f"{target}?banco=cancelado")
    try:
        api = service.client()
        conn = service.finish_connection(session, code, state, api)
        service.sync(session, conn, api)
    except BankError:
        return RedirectResponse(f"{target}?banco=error")
    return RedirectResponse(f"{target}?banco=ok")


@router.post("/sync")
def sync(session: SessionDep, user: CurrentUser, api: BankDep, tasks: BackgroundTasks) -> dict:
    created, errors = 0, []
    for conn in session.scalars(
        select(BankConnection).where(
            BankConnection.user_id == user.id, BankConnection.session_id.is_not(None)
        )
    ):
        if service.expired(conn):
            errors.append(f"{conn.bank}: el permiso ha caducado, vuelve a conectarlo")
            continue
        try:
            created += service.sync(session, conn, api)
        except BankError as e:
            errors.append(f"{conn.bank}: {e}")
    refresh_later(tasks, user)
    return {"created": created, "errors": errors}


@router.delete("/connections/{connection_id}", status_code=204)
def disconnect(connection_id: int, session: SessionDep, user: CurrentUser) -> None:
    conn = session.get(BankConnection, connection_id)
    if conn is None or conn.user_id != user.id:
        raise HTTPException(404, "Conexión no encontrada")
    session.delete(conn)  # los movimientos ya importados se quedan
    session.commit()


@router.post("/scan")
def scan(session: SessionDep, user: CurrentUser, provider: ProviderDep, tasks: BackgroundTasks):
    """Mira la carpeta vigilada e importa los extractos nuevos."""
    if settings.demo_mode:
        return {"files": []}
    files = service.scan_folder(session, user, provider)
    if any(f["created"] for f in files):
        refresh_later(tasks, user)
    return {"files": files}
