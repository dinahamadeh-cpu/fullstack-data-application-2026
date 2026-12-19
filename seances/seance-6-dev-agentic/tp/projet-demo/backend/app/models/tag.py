from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKey,
    Integer,
    PrimaryKeyConstraint,
    String,
    Table,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.item import Item


item_tags = Table(
    "item_tags",
    Base.metadata,
    Column(
        "item_id",
        ForeignKey("items.id", ondelete="CASCADE", name="fk_item_tags_item_id_items"),
        nullable=False,
    ),
    Column(
        "tag_id",
        ForeignKey("tags.id", ondelete="CASCADE", name="fk_item_tags_tag_id_tags"),
        nullable=False,
    ),
    PrimaryKeyConstraint("item_id", "tag_id", name="pk_item_tags"),
)


class Tag(Base):
    __tablename__ = "tags"
    __table_args__ = (
        CheckConstraint("length(trim(nom)) > 0", name="ck_tags_nom_non_vide"),
        CheckConstraint("nom = lower(trim(nom))", name="ck_tags_nom_normalise"),
        CheckConstraint("length(nom) <= 50", name="ck_tags_nom_length"),
        UniqueConstraint("nom", name="uq_tags_nom"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nom: Mapped[str] = mapped_column(String(50), nullable=False)

    items: Mapped[list["Item"]] = relationship(
        secondary=item_tags,
        back_populates="tags",
    )
