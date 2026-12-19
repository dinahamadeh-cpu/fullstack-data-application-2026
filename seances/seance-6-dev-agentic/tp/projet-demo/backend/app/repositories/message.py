from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.orm import Session

from app.models.item import Item
from app.models.message import Message
from app.models.reservation import Reservation


class MessageRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_by_reservation(self, reservation_id: int) -> list[Message]:
        stmt = (
            select(Message)
            .where(Message.reservation_id == reservation_id)
            .order_by(Message.created_at.asc(), Message.id.asc())
            .execution_options(populate_existing=True)
        )
        return list(self.db.scalars(stmt).all())

    def add(
        self,
        *,
        reservation_id: int,
        auteur_id: int,
        contenu: str,
    ) -> Message:
        message = Message(
            reservation_id=reservation_id,
            auteur_id=auteur_id,
            contenu=contenu,
        )
        self.db.add(message)
        self.db.flush()
        self.db.refresh(message)
        return message

    def mark_unread_from_author_as_read(
        self,
        reservation_id: int,
        auteur_id: int,
    ) -> None:
        stmt = (
            update(Message)
            .where(
                Message.reservation_id == reservation_id,
                Message.auteur_id == auteur_id,
                Message.lu_at.is_(None),
            )
            .values(lu_at=func.now())
            .execution_options(synchronize_session=False)
        )
        self.db.execute(stmt)
        self.db.flush()

    def count_unread_from_author(
        self,
        reservation_id: int,
        auteur_id: int,
    ) -> int:
        stmt = select(func.count(Message.id)).where(
            Message.reservation_id == reservation_id,
            Message.auteur_id == auteur_id,
            Message.lu_at.is_(None),
        )
        return int(self.db.scalar(stmt) or 0)

    def unread_counts_for_item(
        self,
        item_id: int,
        user_id: int,
    ) -> list[tuple[int, int]]:
        is_participant = or_(
            Reservation.borrower_id == user_id,
            Item.owner_id == user_id,
        )
        message_from_other_participant = or_(
            and_(
                Reservation.borrower_id == user_id,
                Message.auteur_id == Item.owner_id,
            ),
            and_(
                Item.owner_id == user_id,
                Message.auteur_id == Reservation.borrower_id,
            ),
        )
        stmt = (
            select(Reservation.id, func.count(Message.id))
            .join(Reservation.item)
            .outerjoin(
                Message,
                and_(
                    Message.reservation_id == Reservation.id,
                    Message.lu_at.is_(None),
                    message_from_other_participant,
                ),
            )
            .where(
                Reservation.item_id == item_id,
                is_participant,
            )
            .group_by(Reservation.id)
            .order_by(Reservation.id.asc())
        )
        return [
            (int(reservation_id), int(count))
            for reservation_id, count in self.db.execute(stmt).all()
        ]
