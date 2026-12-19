"""add categories and tags

Revision ID: ab17e4c92d60
Revises: f42a9b16c0e1
Create Date: 2026-12-19 13:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "ab17e4c92d60"
down_revision: Union[str, Sequence[str], None] = "f42a9b16c0e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "categories",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nom", sa.String(length=80), nullable=False),
        sa.Column("nom_normalise", sa.String(length=80), nullable=False),
        sa.CheckConstraint(
            "length(trim(nom)) > 0",
            name="ck_categories_nom_non_vide",
        ),
        sa.CheckConstraint(
            "nom_normalise = lower(trim(nom))",
            name="ck_categories_nom_normalise",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nom_normalise", name="uq_categories_nom_normalise"),
    )
    op.create_table(
        "tags",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nom", sa.String(length=50), nullable=False),
        sa.CheckConstraint("length(trim(nom)) > 0", name="ck_tags_nom_non_vide"),
        sa.CheckConstraint("nom = lower(trim(nom))", name="ck_tags_nom_normalise"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nom", name="uq_tags_nom"),
    )
    op.add_column(
        "items",
        sa.Column("categorie_id", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_items_categorie_id_categories",
        "items",
        "categories",
        ["categorie_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_items_categorie_id",
        "items",
        ["categorie_id"],
        unique=False,
    )
    op.create_table(
        "item_tags",
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("tag_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["items.id"],
            name="fk_item_tags_item_id_items",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tag_id"],
            ["tags.id"],
            name="fk_item_tags_tag_id_tags",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("item_id", "tag_id", name="pk_item_tags"),
    )

    categories = sa.table(
        "categories",
        sa.column("nom", sa.String(length=80)),
        sa.column("nom_normalise", sa.String(length=80)),
    )
    op.bulk_insert(
        categories,
        [
            {"nom": "Bricolage", "nom_normalise": "bricolage"},
            {"nom": "Audiovisuel", "nom_normalise": "audiovisuel"},
            {"nom": "Camping", "nom_normalise": "camping"},
            {"nom": "Électronique", "nom_normalise": "électronique"},
        ],
    )


def downgrade() -> None:
    op.drop_table("item_tags")
    op.drop_index("ix_items_categorie_id", table_name="items")
    op.drop_constraint(
        "fk_items_categorie_id_categories",
        "items",
        type_="foreignkey",
    )
    op.drop_column("items", "categorie_id")
    op.drop_table("tags")
    op.drop_table("categories")
