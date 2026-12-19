"""add user role

Revision ID: f42a9b16c0e1
Revises: 511b940c79e6
Create Date: 2026-12-19 12:53:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "f42a9b16c0e1"
down_revision: Union[str, Sequence[str], None] = "511b940c79e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "role",
            sa.String(length=20),
            server_default="'member'",
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "ck_users_role_valide",
        "users",
        "role IN ('member', 'admin')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_users_role_valide", "users", type_="check")
    op.drop_column("users", "role")
