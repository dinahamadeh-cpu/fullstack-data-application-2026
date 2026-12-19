from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.item import Item


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (
        CheckConstraint(
            "length(trim(nom)) > 0",
            name="ck_categories_nom_non_vide",
        ),
        CheckConstraint(
            "nom_normalise = lower(trim(nom))",
            name="ck_categories_nom_normalise",
        ),
        UniqueConstraint("nom_normalise", name="uq_categories_nom_normalise"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nom: Mapped[str] = mapped_column(String(80), nullable=False)
    nom_normalise: Mapped[str] = mapped_column(String(80), nullable=False)

    items: Mapped[list["Item"]] = relationship(back_populates="categorie")
