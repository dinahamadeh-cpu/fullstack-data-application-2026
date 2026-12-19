from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, CheckConstraint, Date, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.avis import Avis
    from app.models.etat_des_lieux import EtatDesLieux
    from app.models.item import Item
    from app.models.message import Message
    from app.models.passation import PassationPin
    from app.models.user import User


class Reservation(Base):
    __tablename__ = "reservations"
    __table_args__ = (
        CheckConstraint("date_fin > date_debut", name="dates_coherentes"),
        CheckConstraint(
            "statut IN ('active', 'annulee', 'terminee', 'litige')",
            name="statut_valide",
        ),
        CheckConstraint(
            "prix_total_fige IS NULL OR prix_total_fige >= 0",
            name="ck_reservations_prix_total_fige_non_negatif",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    borrower_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    date_debut: Mapped[date] = mapped_column(Date, nullable=False)
    date_fin: Mapped[date] = mapped_column(Date, nullable=False)
    prix_total_fige: Mapped[Decimal | None] = mapped_column(
        Numeric(8, 2), nullable=True
    )
    detail_tarification: Mapped[dict[str, Any] | None] = mapped_column(
        JSON, nullable=True
    )
    statut: Mapped[str] = mapped_column(
        String(20),
        default="active",
        server_default="'active'",
        nullable=False,
    )

    item: Mapped["Item"] = relationship(back_populates="reservations")
    borrower: Mapped["User"] = relationship(back_populates="reservations")
    avis: Mapped["Avis | None"] = relationship(
        back_populates="reservation",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    passation_pin: Mapped["PassationPin | None"] = relationship(
        back_populates="reservation",
        cascade="all, delete-orphan",
        passive_deletes=True,
        uselist=False,)
    etats_des_lieux: Mapped[list["EtatDesLieux"]] = relationship(
        back_populates="reservation",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    messages: Mapped[list["Message"]] = relationship(
        back_populates="reservation",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
