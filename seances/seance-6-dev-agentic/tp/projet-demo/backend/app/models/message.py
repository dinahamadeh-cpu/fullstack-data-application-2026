from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    PrimaryKeyConstraint,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.reservation import Reservation
    from app.models.user import User


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        CheckConstraint(
            "length(contenu) BETWEEN 1 AND 1000",
            name="ck_messages_contenu_longueur",
        ),
        Index(
            "ix_messages_reservation_created_at_id",
            "reservation_id",
            "created_at",
            "id",
        ),
        PrimaryKeyConstraint("id", name="pk_messages"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    reservation_id: Mapped[int] = mapped_column(
        ForeignKey(
            "reservations.id",
            name="fk_messages_reservation_id_reservations",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    auteur_id: Mapped[int] = mapped_column(
        ForeignKey(
            "users.id",
            name="fk_messages_auteur_id_users",
            ondelete="CASCADE",
        ),
        index=True,
        nullable=False,
    )
    contenu: Mapped[str] = mapped_column(String(1000), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    lu_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    reservation: Mapped["Reservation"] = relationship(
        back_populates="messages",
    )
    auteur: Mapped["User"] = relationship(back_populates="messages")
