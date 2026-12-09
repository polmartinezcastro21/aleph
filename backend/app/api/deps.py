"""Dependencias comunes de la API."""

from typing import Annotated

from fastapi import Cookie, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import auth
from app.db import get_session
from app.models import User

SessionDep = Annotated[Session, Depends(get_session)]


def get_current_user(
    session: SessionDep,
    cartera_session: Annotated[str | None, Cookie()] = None,
) -> User:
    """Usuario de la sesión iniciada. Sin sesión válida, la API responde 401."""
    user = auth.user_from_token(session, cartera_session)
    if user is None:
        raise HTTPException(401, "Hay que iniciar sesión")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def users_for_tasks(session: Session) -> list[User]:
    """Usuarios para las tareas automáticas (alertas, informes): todos los que tienen cuenta.

    Si aún nadie ha creado contraseña (instalación nueva), el primer usuario.
    """
    with_password = list(
        session.scalars(select(User).where(User.password_hash.is_not(None)).order_by(User.id))
    )
    if with_password:
        return with_password
    first = session.scalar(select(User).order_by(User.id).limit(1))
    if first is None:
        first = User(name="Usuario")
        session.add(first)
        session.commit()
    return [first]
