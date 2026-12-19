from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.favori import Favori
    from app.models.item import Item
    from app.models.message import Message
    from app.models.reservation import Reservation
    from app.models.signalement import Signalement


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('member', 'admin')",
            name="ck_users_role_valide",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(80), nullable=False)
    role: Mapped[str] = mapped_column(
        String(20),
        default="member",
        server_default="'member'",
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    items: Mapped[list["Item"]] = relationship(
        back_populates="owner",
        cascade="all, delete-orphan",
    )
    reservations: Mapped[list["Reservation"]] = relationship(
        back_populates="borrower",
        cascade="all, delete-orphan",
    )
    favoris: Mapped[list["Favori"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    messages: Mapped[list["Message"]] = relationship(
        back_populates="auteur",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    signalements: Mapped[list["Signalement"]] = relationship(
        back_populates="reporter",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
