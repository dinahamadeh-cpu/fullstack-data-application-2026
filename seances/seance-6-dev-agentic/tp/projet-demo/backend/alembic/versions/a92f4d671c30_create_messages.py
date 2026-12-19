"""create messages table

Revision ID: a92f4d671c30
Revises: f6cc15a794c6
Create Date: 2026-12-19

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a92f4d671c30"
down_revision: Union[str, Sequence[str], None] = (
    "f6cc15a794c6",
    "ab17e4c92d60",
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "messages",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("reservation_id", sa.Integer(), nullable=False),
        sa.Column("auteur_id", sa.Integer(), nullable=False),
        sa.Column("contenu", sa.String(length=1000), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("lu_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "length(contenu) BETWEEN 1 AND 1000",
            name="ck_messages_contenu_longueur",
        ),
        sa.ForeignKeyConstraint(
            ["auteur_id"],
            ["users.id"],
            name="fk_messages_auteur_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reservation_id"],
            ["reservations.id"],
            name="fk_messages_reservation_id_reservations",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_messages"),
    )
    op.create_index(
        "ix_messages_auteur_id",
        "messages",
        ["auteur_id"],
        unique=False,
    )
    op.create_index(
        "ix_messages_reservation_created_at_id",
        "messages",
        ["reservation_id", "created_at", "id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_messages_reservation_created_at_id",
        table_name="messages",
    )
    op.drop_index("ix_messages_auteur_id", table_name="messages")
    op.drop_table("messages")
