"""add tariffs and reservation price snapshots

Revision ID: e5b7c9a1d3f0
Revises: 511b940c79e6
Create Date: 2026-12-19

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e5b7c9a1d3f0"
down_revision: Union[str, Sequence[str], None] = "511b940c79e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "items",
        sa.Column("remise_3j_pct", sa.Numeric(5, 2), nullable=True),
    )
    op.add_column(
        "items",
        sa.Column("remise_7j_pct", sa.Numeric(5, 2), nullable=True),
    )
    op.add_column(
        "items",
        sa.Column("forfait_weekend", sa.Numeric(8, 2), nullable=True),
    )
    op.create_check_constraint(
        "ck_items_remise_3j_pct_range",
        "items",
        "remise_3j_pct IS NULL OR "
        "(remise_3j_pct >= 0 AND remise_3j_pct < 100)",
    )
    op.create_check_constraint(
        "ck_items_remise_7j_pct_range",
        "items",
        "remise_7j_pct IS NULL OR "
        "(remise_7j_pct >= 0 AND remise_7j_pct < 100)",
    )
    op.create_check_constraint(
        "ck_items_remises_ordre_coherent",
        "items",
        "remise_3j_pct IS NULL OR remise_7j_pct IS NULL OR "
        "remise_7j_pct >= remise_3j_pct",
    )
    op.create_check_constraint(
        "ck_items_forfait_weekend_positif",
        "items",
        "forfait_weekend IS NULL OR forfait_weekend > 0",
    )

    op.add_column(
        "reservations",
        sa.Column("prix_total_fige", sa.Numeric(8, 2), nullable=True),
    )
    op.add_column(
        "reservations",
        sa.Column("detail_tarification", sa.JSON(), nullable=True),
    )
    op.create_check_constraint(
        "ck_reservations_prix_total_fige_non_negatif",
        "reservations",
        "prix_total_fige IS NULL OR prix_total_fige >= 0",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_reservations_prix_total_fige_non_negatif",
        "reservations",
        type_="check",
    )
    op.drop_column("reservations", "detail_tarification")
    op.drop_column("reservations", "prix_total_fige")

    op.drop_constraint(
        "ck_items_forfait_weekend_positif",
        "items",
        type_="check",
    )
    op.drop_constraint(
        "ck_items_remises_ordre_coherent",
        "items",
        type_="check",
    )
    op.drop_constraint(
        "ck_items_remise_7j_pct_range",
        "items",
        type_="check",
    )
    op.drop_constraint(
        "ck_items_remise_3j_pct_range",
        "items",
        type_="check",
    )
    op.drop_column("items", "forfait_weekend")
    op.drop_column("items", "remise_7j_pct")
    op.drop_column("items", "remise_3j_pct")
