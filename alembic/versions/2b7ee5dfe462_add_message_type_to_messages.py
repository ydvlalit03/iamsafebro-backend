"""add message_type to messages

Revision ID: 2b7ee5dfe462
Revises: e85cabf2b09d
Create Date: 2026-02-17 00:18:11.992186

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '2b7ee5dfe462'
down_revision: Union[str, None] = 'e85cabf2b09d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('messages', sa.Column('message_type', sa.String(20), nullable=False, server_default='text'))


def downgrade() -> None:
    op.drop_column('messages', 'message_type')
