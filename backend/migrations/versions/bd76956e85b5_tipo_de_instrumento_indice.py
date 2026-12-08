"""tipo de instrumento: indice

Revision ID: bd76956e85b5
Revises: 946bd4004583
Create Date: 2026-12-08 23:06:29.579178

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'bd76956e85b5'
down_revision: Union[str, Sequence[str], None] = '946bd4004583'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Alembic no detecta valores nuevos en un ENUM: se añade a mano.
    op.execute("ALTER TYPE instrument_type ADD VALUE IF NOT EXISTS 'index'")


def downgrade() -> None:
    """Downgrade schema."""
    # PostgreSQL no permite quitar un valor de un ENUM sin recrear el tipo; si hay índices
    # guardados, hay que borrarlos antes. Se deja sin hacer a propósito.
    pass
