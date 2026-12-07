"""Conexión a PostgreSQL con SQLAlchemy."""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):
    """Clase base de todas las tablas (modelos)."""


def get_session() -> Iterator[Session]:
    """Da una sesión de base de datos a cada petición y la cierra al terminar."""
    with SessionLocal() as session:
        yield session
