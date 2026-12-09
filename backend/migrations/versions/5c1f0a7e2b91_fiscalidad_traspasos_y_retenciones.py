"""fiscalidad: traspasos y retenciones

Revision ID: 5c1f0a7e2b91
Revises: 0e56b4a13f6e
Create Date: 2026-12-09 10:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5c1f0a7e2b91'
down_revision: Union[str, Sequence[str], None] = '0e56b4a13f6e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Alembic no detecta valores nuevos en un ENUM: se añaden a mano.
    op.execute("ALTER TYPE transaction_type ADD VALUE IF NOT EXISTS 'transfer_out'")
    op.execute("ALTER TYPE transaction_type ADD VALUE IF NOT EXISTS 'transfer_in'")
    op.add_column(
        'transactions',
        sa.Column('withholding', sa.Numeric(precision=12, scale=2), server_default='0', nullable=False),
    )
    op.add_column('transactions', sa.Column('transfer_group', sa.Integer(), nullable=True))
    op.create_index(
        op.f('ix_transactions_transfer_group'), 'transactions', ['transfer_group'], unique=False
    )
    op.create_check_constraint('withholding_not_negative', 'transactions', 'withholding >= 0')


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('withholding_not_negative', 'transactions', type_='check')
    op.drop_index(op.f('ix_transactions_transfer_group'), table_name='transactions')
    op.drop_column('transactions', 'transfer_group')
    op.drop_column('transactions', 'withholding')
    # Los valores del ENUM se dejan (PostgreSQL no permite quitarlos sin recrear el tipo).
