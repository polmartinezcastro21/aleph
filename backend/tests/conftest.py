import pytest
from sqlalchemy.orm import Session

from app.db import engine


@pytest.fixture
def session():
    """Sesión dentro de una transacción que se deshace al acabar: los tests no ensucian la BD."""
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection, join_transaction_mode="create_savepoint") as s:
            yield s
        transaction.rollback()
