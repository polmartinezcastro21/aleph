# Los tests usan su propia base de datos (cartera_test), nunca la real.
# Tiene que ir antes de importar el resto de la app.
from app.config import settings

TEST_DATABASE_URL = settings.database_url.rsplit("/", 1)[0] + "/cartera_test"
settings.database_url = TEST_DATABASE_URL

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


@pytest.fixture
def session():
    """Sesión dentro de una transacción que se deshace al acabar: los tests no ensucian la BD."""
    with db.engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection, join_transaction_mode="create_savepoint") as s:
            yield s
        transaction.rollback()
