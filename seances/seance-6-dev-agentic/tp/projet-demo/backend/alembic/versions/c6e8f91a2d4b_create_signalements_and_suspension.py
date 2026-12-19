"""create signalements and add item suspension

Revision ID: c6e8f91a2d4b
Revises: a92f4d671c30
Create Date: 2026-12-19

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c6e8f91a2d4b"
down_revision: Union[str, Sequence[str], None] = "a92f4d671c30"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "items",
        sa.Column(
            "suspendue",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.create_table(
        "signalements",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("reporter_id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("motif", sa.String(length=30), nullable=False),
        sa.Column("commentaire", sa.String(length=500), nullable=False),
        sa.Column(
            "statut",
            sa.String(length=20),
            server_default="'en_attente'",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("traite_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "motif IN ('arnaque', 'objet_interdit', 'comportement', 'autre')",
            name="ck_signalements_motif_valide",
        ),
        sa.CheckConstraint(
            "length(trim(commentaire)) BETWEEN 1 AND 500",
            name="ck_signalements_commentaire_longueur",
        ),
        sa.CheckConstraint(
            "statut IN ('en_attente', 'valide', 'rejete')",
            name="ck_signalements_statut_valide",
        ),
        sa.ForeignKeyConstraint(
            ["reporter_id"],
            ["users.id"],
            name="fk_signalements_reporter_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["items.id"],
            name="fk_signalements_item_id_items",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_signalements"),
        sa.UniqueConstraint(
            "reporter_id",
            "item_id",
            name="uq_signalements_reporter_item",
        ),
    )
    op.create_index(
        "ix_signalements_reporter_id",
        "signalements",
        ["reporter_id"],
        unique=False,
    )
    op.create_index(
        "ix_signalements_item_id",
        "signalements",
        ["item_id"],
        unique=False,
    )
    op.create_index(
        "ix_signalements_statut_created_at_id",
        "signalements",
        ["statut", "created_at", "id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_signalements_statut_created_at_id",
        table_name="signalements",
    )
    op.drop_index("ix_signalements_item_id", table_name="signalements")
    op.drop_index("ix_signalements_reporter_id", table_name="signalements")
    op.drop_table("signalements")
    op.drop_column("items", "suspendue")
