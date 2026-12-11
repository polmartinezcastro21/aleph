# Los tests usan su propia base de datos (cartera_test), nunca la real.
# Tiene que ir antes de importar el resto de la app.
from app.config import settings

TEST_DATABASE_URL = settings.database_url.rsplit("/", 1)[0] + "/cartera_test"
settings.database_url = TEST_DATABASE_URL
# El Excel de los tests va a una carpeta temporal, nunca al de Documentos.
import tempfile  # noqa: E402

settings.live_update_minutes = 0  # en los tests no se buscan noticias de verdad
settings.excel_path = str(__import__("pathlib").Path(tempfile.gettempdir()) / "cartera-tests.xlsx")

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app import db  # noqa: E402

db.engine.dispose()
db.engine = db.create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
db.SessionLocal.configure(bind=db.engine)


@pytest.fixture(scope="session", autouse=True)
def test_database():
    """Deja la base de datos de tests con la última versión de las tablas."""
    command.upgrade(Config("alembic.ini"), "head")


def pytest_configure(config):
    config.addinivalue_line("markers", "real_auth: probar el inicio de sesión de verdad")


@pytest.fixture(autouse=True)
def logged_in(request):
    """Por defecto, los tests de la API actúan como un usuario con sesión iniciada.

    Los tests marcados con @pytest.mark.real_auth prueban el inicio de sesión de verdad.
    """
    from typing import Annotated

    from fastapi import Depends
    from sqlalchemy import select

    from app.api.deps import get_current_user
    from app.db import get_session
    from app.main import app
    from app.models import User

    if request.node.get_closest_marker("real_auth"):
        yield
        return

    def test_user(s: Annotated[Session, Depends(get_session)]):
        user = s.scalar(select(User).where(User.email == "test@cartera.local"))
        if user is None:
            user = User(name="Test", email="test@cartera.local")
            s.add(user)
            s.flush()
        return user

    app.dependency_overrides[get_current_user] = test_user
    yield
    app.dependency_overrides.pop(get_current_user, None)


@pytest.fixture
def session():
    """Sesión dentro de una transacción que se deshace al acabar: los tests no ensucian la BD."""
    with db.engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection, join_transaction_mode="create_savepoint") as s:
            yield s
        transaction.rollback()
