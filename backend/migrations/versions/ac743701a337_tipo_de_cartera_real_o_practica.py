"""tipo de cartera: real o practica

Revision ID: ac743701a337
Revises: 23dea14e197d
Create Date: 2026-12-07 18:06:02.894308

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ac743701a337'
down_revision: Union[str, Sequence[str], None] = '23dea14e197d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Al añadir una columna, Alembic no crea el tipo ENUM de PostgreSQL: hay que crearlo antes.
    portfolio_kind = sa.Enum('real', 'practice', name='portfolio_kind')
    portfolio_kind.create(op.get_bind(), checkfirst=True)
    op.add_column('portfolios', sa.Column('kind', portfolio_kind, server_default='real', nullable=False))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('portfolios', 'kind')
    sa.Enum(name='portfolio_kind').drop(op.get_bind(), checkfirst=True)
