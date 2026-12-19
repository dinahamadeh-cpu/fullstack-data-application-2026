from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.category import Category
    from app.models.favori import Favori
    from app.models.reservation import Reservation
    from app.models.signalement import Signalement
    from app.models.tag import Tag
    from app.models.user import User


class Item(Base):
    __tablename__ = "items"
    __table_args__ = (
        CheckConstraint("tarif_jour > 0", name="ck_items_tarif_jour_positif"),
        CheckConstraint(
            "remise_3j_pct IS NULL OR "
            "(remise_3j_pct >= 0 AND remise_3j_pct < 100)",
            name="ck_items_remise_3j_pct_range",
        ),
        CheckConstraint(
            "remise_7j_pct IS NULL OR "
            "(remise_7j_pct >= 0 AND remise_7j_pct < 100)",
            name="ck_items_remise_7j_pct_range",
        ),
        CheckConstraint(
            "remise_3j_pct IS NULL OR remise_7j_pct IS NULL OR "
            "remise_7j_pct >= remise_3j_pct",
            name="ck_items_remises_ordre_coherent",
        ),
        CheckConstraint(
            "forfait_weekend IS NULL OR forfait_weekend > 0",
            name="ck_items_forfait_weekend_positif",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    categorie_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "categories.id",
            ondelete="SET NULL",
            name="fk_items_categorie_id_categories",
        ),
        index=True,
        nullable=True,
    )
    titre: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    tarif_jour: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    remise_3j_pct: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2), nullable=True
    )
    remise_7j_pct: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2), nullable=True
    )
    forfait_weekend: Mapped[Decimal | None] = mapped_column(
        Numeric(8, 2), nullable=True
    )
    disponible: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default="true",
        nullable=False,
    )
    suspendue: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    owner: Mapped["User"] = relationship(back_populates="items")
    categorie: Mapped["Category | None"] = relationship(back_populates="items")
    tags: Mapped[list["Tag"]] = relationship(
        secondary="item_tags",
        back_populates="items",
    )
    reservations: Mapped[list["Reservation"]] = relationship(
        back_populates="item",
        cascade="all, delete-orphan",
    )
    favoris: Mapped[list["Favori"]] = relationship(
        back_populates="item",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    signalements: Mapped[list["Signalement"]] = relationship(
        back_populates="item",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )