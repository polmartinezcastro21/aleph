"""Dependencias comunes de la API."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import User

SessionDep = Annotated[Session, Depends(get_session)]


def get_current_user(session: SessionDep) -> User:
    """Usuario que hace la petición.

    Aún no hay login: se usa el primer usuario (y se crea si no existe). Cuando haya login,
    solo cambia esta función; el resto de la API ya trabaja "por usuario".
    """
    user = session.scalar(select(User).order_by(User.id).limit(1))
    if user is None:
        user = User(name="Pol")
        session.add(user)
        session.commit()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
