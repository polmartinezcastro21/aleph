"""API de informes en PDF."""

import re
from datetime import date

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, SessionDep
from app.reports import monthly

router = APIRouter(prefix="/api/reports", tags=["informes"])

NAME = re.compile(r"^informe-\d{4}-\d{2}\.pdf$")  # solo se sirven estos archivos


class ReportIn(BaseModel):
    year: int = Field(ge=2000, le=2100)
    month: int = Field(ge=1, le=12)


@router.get("")
def list_reports() -> list[dict]:
    if not monthly.REPORTS_DIR.exists():
        return []
    files = sorted(monthly.REPORTS_DIR.glob("informe-*.pdf"), reverse=True)
    return [{"name": f.name, "size_kb": round(f.stat().st_size / 1024)} for f in files]


@router.post("", status_code=201)
def create_report(body: ReportIn, session: SessionDep, user: CurrentUser) -> dict:
    if date(body.year, body.month, 1) > date.today():
        raise HTTPException(422, "Ese mes aún no ha empezado")
    path = monthly.generate(session, user, body.year, body.month)
    return {"name": path.name}


@router.get("/{name}")
def download(name: str) -> FileResponse:
    # Validar el nombre evita que alguien pida otros archivos del disco (p. ej. "../.env").
    if not NAME.match(name):
        raise HTTPException(404, "Informe no encontrado")
    path = monthly.REPORTS_DIR / name
    if not path.exists():
        raise HTTPException(404, "Informe no encontrado")
    return FileResponse(path, media_type="application/pdf", filename=name)
