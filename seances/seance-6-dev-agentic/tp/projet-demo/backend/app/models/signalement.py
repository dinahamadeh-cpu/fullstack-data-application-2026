from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.item import Item
    from app.models.user import User


class Signalement(Base):
    __tablename__ = "signalements"
    __table_args__ = (
        CheckConstraint(
            "motif IN ('arnaque', 'objet_interdit', 'comportement', 'autre')",
            name="ck_signalements_motif_valide",
        ),
        CheckConstraint(
            "length(trim(commentaire)) BETWEEN 1 AND 500",
            name="ck_signalements_commentaire_longueur",
        ),
        CheckConstraint(
            "statut IN ('en_attente', 'valide', 'rejete')",
            name="ck_signalements_statut_valide",
        ),
        UniqueConstraint(
            "reporter_id",
            "item_id",
            name="uq_signalements_reporter_item",
        ),
        Index(
            "ix_signalements_statut_created_at_id",
            "statut",
            "created_at",
            "id",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    reporter_id: Mapped[int] = mapped_column(
        ForeignKey(
            "users.id",
            name="fk_signalements_reporter_id_users",
            ondelete="CASCADE",
        ),
        index=True,
        nullable=False,
    )
    item_id: Mapped[int] = mapped_column(
        ForeignKey(
            "items.id",
            name="fk_signalements_item_id_items",
            ondelete="CASCADE",
        ),
        index=True,
        nullable=False,
    )
    motif: Mapped[str] = mapped_column(String(30), nullable=False)
    commentaire: Mapped[str] = mapped_column(String(500), nullable=False)
    statut: Mapped[str] = mapped_column(
        String(20),
        default="en_attente",
        server_default="'en_attente'",
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    traite_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    reporter: Mapped["User"] = relationship(back_populates="signalements")
    item: Mapped["Item"] = relationship(back_populates="signalements")
