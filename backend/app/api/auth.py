"""API de inicio de sesión."""

from typing import Annotated

from fastapi import APIRouter, Cookie, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app import auth
from app.api.deps import SessionDep
from app.config import settings
from app.models import User

router = APIRouter(prefix="/api/auth", tags=["sesión"])


class SetupIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(max_length=200)


class LoginIn(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(max_length=200)


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        auth.COOKIE,
        token,
        max_age=auth.SESSION_DAYS * 86400,
        httponly=True,
        samesite="lax",
        secure=settings.secure_cookies,
        path="/",
    )


def _user_out(user: User) -> dict:
    return {"id": user.id, "name": user.name, "email": user.email}


DEMO_EMAIL = "demo@cartera.local"


def _setup_required(session) -> bool:
    if settings.demo_mode:  # en la demo nadie puede "quedarse" la cuenta
        return False
    return not session.scalar(select(func.count()).where(User.password_hash.is_not(None)))


@router.get("/status")
def status(session: SessionDep, cartera_session: Annotated[str | None, Cookie()] = None) -> dict:
    user = auth.user_from_token(session, cartera_session)
    return {
        "setup_required": _setup_required(session),
        "registration_open": settings.allow_registration and not settings.demo_mode,
        "demo_mode": settings.demo_mode,
        "user": _user_out(user) if user else None,
    }


@router.post("/setup")
def setup(body: SetupIn, response: Response, session: SessionDep) -> dict:
    """Primera vez: crear la contraseña. Se usa el usuario que ya existe (con sus carteras)."""
    if not _setup_required(session):
        raise HTTPException(409, "La cuenta ya está configurada: inicia sesión")
    return _create_account(body, response, session, reuse_first=True)


@router.post("/demo")
def demo(response: Response, session: SessionDep) -> dict:
    """Entrar en la demo sin contraseña (solo si la app está en modo demo)."""
    if not settings.demo_mode:
        raise HTTPException(404, "No es una demo")
    user = session.scalar(select(User).where(User.email == DEMO_EMAIL))
    if user is None:
        raise HTTPException(503, "La demo aún no tiene datos (python -m app.cli demo)")
    _set_cookie(response, auth.create_session(session, user))
    return _user_out(user)


@router.post("/register")
def register(body: SetupIn, response: Response, session: SessionDep) -> dict:
    if not settings.allow_registration or settings.demo_mode:
        raise HTTPException(403, "El registro de nuevos usuarios está cerrado")
    return _create_account(body, response, session, reuse_first=False)


def _create_account(body: SetupIn, response: Response, session, reuse_first: bool) -> dict:
    if problem := auth.password_problem(body.password):
        raise HTTPException(422, problem)
    email = body.email.strip().lower()
    if session.scalar(select(User).where(func.lower(User.email) == email)):
        raise HTTPException(409, "Ya hay una cuenta con ese correo")
    user = session.scalar(select(User).order_by(User.id).limit(1)) if reuse_first else None
    if user is None:
        user = User(name=body.name)
        session.add(user)
    user.name, user.email = body.name.strip(), email
    user.password_hash = auth.hash_password(body.password)
    session.commit()
    _set_cookie(response, auth.create_session(session, user))
    return _user_out(user)


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, session: SessionDep) -> dict:
    key = request.client.host if request.client else "?"
    if auth.throttle.blocked(key):
        raise HTTPException(429, "Demasiados intentos fallidos. Espera unos minutos.")
    user = session.scalar(select(User).where(func.lower(User.email) == body.email.strip().lower()))
    if user is None or not auth.verify_password(body.password, user.password_hash):
        auth.throttle.fail(key)
        # Mismo mensaje en los dos casos: no se revela si el correo existe.
        raise HTTPException(401, "Correo o contraseña incorrectos")
    auth.throttle.reset(key)
    _set_cookie(response, auth.create_session(session, user))
    return _user_out(user)


@router.post("/logout", status_code=204)
def logout(
    response: Response, session: SessionDep, cartera_session: Annotated[str | None, Cookie()] = None
) -> None:
    auth.end_session(session, cartera_session)
    response.delete_cookie(auth.COOKIE, path="/")
