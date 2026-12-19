from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.models.message import Message
from app.models.reservation import Reservation
from app.models.user import User
from app.repositories.item import ItemRepository
from app.repositories.message import MessageRepository
from app.repositories.reservation import ReservationRepository
from app.schemas.message import MessageCreate, MessageUnreadCount


class MessageService:
    def __init__(self, db: Session) -> None:
        self.repo = MessageRepository(db)
        self.reservation_repo = ReservationRepository(db)
        self.item_repo = ItemRepository(db)

    def get_messages(
        self,
        reservation_id: int,
        user: User,
    ) -> list[Message]:
        reservation = self._get_authorized_reservation(reservation_id, user)
        if user.role != "admin":
            other_participant_id = self._other_participant_id(reservation, user)
            if other_participant_id != user.id:
                self.repo.mark_unread_from_author_as_read(
                    reservation.id,
                    other_participant_id,
                )
        return self.repo.list_by_reservation(reservation.id)

    def create_message(
        self,
        reservation_id: int,
        data: MessageCreate,
        user: User,
    ) -> Message:
        reservation = self._get_authorized_reservation(reservation_id, user)
        if reservation.statut == "annulee":
            raise ConflictError(
                "Une réservation annulée ne permet plus d'envoyer de message"
            )
        return self.repo.add(
            reservation_id=reservation.id,
            auteur_id=user.id,
            contenu=data.contenu,
        )

    def count_unread_messages(
        self,
        reservation_id: int,
        user: User,
    ) -> int:
        reservation = self._get_authorized_reservation(reservation_id, user)
        if user.role == "admin":
            return 0

        other_participant_id = self._other_participant_id(reservation, user)
        if other_participant_id == user.id:
            return 0
        return self.repo.count_unread_from_author(
            reservation.id,
            other_participant_id,
        )

    def list_unread_counts_for_item(
        self,
        item_id: int,
        user: User,
    ) -> list[MessageUnreadCount]:
        if self.item_repo.get(item_id) is None:
            raise NotFoundError(f"Item {item_id} introuvable")
        if user.role == "admin":
            return []

        return [
            MessageUnreadCount(
                reservation_id=reservation_id,
                nombre_non_lus=count,
            )
            for reservation_id, count in self.repo.unread_counts_for_item(
                item_id,
                user.id,
            )
        ]

    def _get_authorized_reservation(
        self,
        reservation_id: int,
        user: User,
    ) -> Reservation:
        reservation = self.reservation_repo.get(reservation_id)
        if reservation is None:
            raise NotFoundError(f"Réservation {reservation_id} introuvable")

        if (
            user.role != "admin"
            and reservation.borrower_id != user.id
            and reservation.item.owner_id != user.id
        ):
            raise ForbiddenError(
                "Seul l'emprunteur, le propriétaire de l'objet ou un "
                "administrateur peut accéder à cette conversation"
            )
        return reservation

    @staticmethod
    def _other_participant_id(
        reservation: Reservation,
        user: User,
    ) -> int:
        if reservation.borrower_id == user.id:
            return reservation.item.owner_id
        return reservation.borrower_id
