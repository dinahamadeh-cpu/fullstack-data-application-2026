"""merge tarifs degressifs and alertes heads

Revision ID: f6cc15a794c6
Revises: e5b7c9a1d3f0, f31a9c2e7b40
Create Date: 2026-12-19 12:05:03.341170

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f6cc15a794c6'
down_revision: Union[str, Sequence[str], None] = ('e5b7c9a1d3f0', 'f31a9c2e7b40')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
