from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy.orm import Session

from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    InvalidInputError,
    NotFoundError,
)
from app.models.item import Item
from app.models.reservation import Reservation
from app.repositories.item import ItemRepository
from app.repositories.reservation import ReservationRepository
from app.repositories.user import UserRepository
from app.schemas.reservation import ReservationCreate, TarificationDetail
from app.services.alerte import AlerteService


def calculer_tarif_reservation(
    date_debut: date,
    date_fin: date,
    tarif_jour: Decimal,
    *,
    remise_3j_pct: Decimal | None,
    remise_7j_pct: Decimal | None,
    forfait_weekend: Decimal | None,
) -> tuple[Decimal, TarificationDetail]:
    if date_fin <= date_debut:
        raise ValueError("La date de fin doit être strictement postérieure à la date de début")

    centime = Decimal("0.01")

    def arrondir(montant: Decimal) -> Decimal:
        return montant.quantize(centime, rounding=ROUND_HALF_UP)

    nb_jours = (date_fin - date_debut).days
    tarif_journalier = arrondir(tarif_jour)
    montant_avant_remise = arrondir(tarif_journalier * nb_jours)

    if nb_jours >= 7 and remise_7j_pct is not None:
        regle_degressive = "remise_7j"
        remise_pct = remise_7j_pct
    elif nb_jours >= 3 and remise_3j_pct is not None:
        regle_degressive = "remise_3j"
        remise_pct = remise_3j_pct
    else:
        regle_degressive = "aucune"
        remise_pct = Decimal("0")

    total_degressif = arrondir(
        montant_avant_remise
        * (Decimal("100") - remise_pct)
        / Decimal("100")
    )
    montant_remise = arrondir(montant_avant_remise - total_degressif)
    forfait_applicable = (
        date_debut.weekday() == 4
        and date_fin.weekday() == 0
        and nb_jours == 3
        and forfait_weekend is not None
    )
    montant_forfait = arrondir(forfait_weekend) if forfait_applicable else None
    if montant_forfait is not None and montant_forfait < total_degressif:
        forfait_retenu = True
        prix_total = montant_forfait
    else:
        forfait_retenu = False
        prix_total = total_degressif
    regle_appliquee = (
        "forfait_weekend"
        if forfait_retenu
        else regle_degressive
        if remise_pct > 0
        else "tarif_journalier"
    )

    details: TarificationDetail = {
        "nb_jours": nb_jours,
        "tarif_journalier_base": format(tarif_journalier, ".2f"),
        "montant_avant_remise": format(montant_avant_remise, ".2f"),
        "regle_degressive": regle_degressive,
        "remise_pct": format(remise_pct, "f"),
        "montant_remise": format(montant_remise, ".2f"),
        "total_tarif_degressif": format(total_degressif, ".2f"),
        "forfait_weekend_configure": (
            format(arrondir(forfait_weekend), ".2f")
            if forfait_weekend is not None
            else None
        ),
        "forfait_weekend_retenu": forfait_retenu,
        "regle_appliquee": regle_appliquee,
        "prix_total": format(prix_total, ".2f"),
    }
    return prix_total, details


class ReservationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = ReservationRepository(db)
        self.item_repo = ItemRepository(db)
        self.user_repo = UserRepository(db)

    def get_reservation(
        self, reservation_id: int, user_id: int | None = None
    ) -> Reservation:
        reservation = self.repo.get(reservation_id)
        if reservation is None:
            raise NotFoundError(f"Réservation {reservation_id} introuvable")
        return reservation

    def list_reservations(
        self,
        *,
        skip: int = 0,
        limit: int = 20,
        item_id: int | None = None,
        borrower_id: int | None = None,
        user_id: int | None = None,
    ) -> list[Reservation]:
        return self.repo.list(
            skip=skip, limit=limit, item_id=item_id, borrower_id=borrower_id
        )

    def estimate_price(
        self,
        item_id: int,
        date_debut: date,
        date_fin: date,
    ) -> tuple[Decimal, TarificationDetail]:
        item = self.item_repo.get(item_id)
        if item is None or item.suspendue:
            raise NotFoundError(f"Item {item_id} introuvable")
        if date_fin <= date_debut:
            raise InvalidInputError(
                "La date de fin doit être strictement postérieure à la date de début"
            )

        return calculer_tarif_reservation(
            date_debut,
            date_fin,
            item.tarif_jour,
            remise_3j_pct=item.remise_3j_pct,
            remise_7j_pct=item.remise_7j_pct,
            forfait_weekend=item.forfait_weekend,
        )

    def create_reservation(
        self, data: ReservationCreate, borrower_id: int
    ) -> Reservation:
        item = self.item_repo.get_for_update(data.item_id)
        if item is None:
            raise NotFoundError(f"Item {data.item_id} introuvable")

        borrower = self.user_repo.get_by_id(borrower_id)
        if borrower is None:
            raise NotFoundError(f"Utilisateur {borrower_id} introuvable")

        if item.owner_id == borrower_id:
            raise ForbiddenError("Un propriétaire ne peut pas réserver son propre matériel")

        if item.suspendue:
            raise ConflictError("Cette annonce est suspendue")
        if not item.disponible:
            raise ConflictError("Cet objet n'est pas disponible à la location")

        if self.repo.has_overlap(data.item_id, data.date_debut, data.date_fin):
            raise ConflictError("Cet objet est déjà réservé sur ce créneau")

        prix_total_fige, detail_tarification = calculer_tarif_reservation(
            data.date_debut,
            data.date_fin,
            item.tarif_jour,
            remise_3j_pct=item.remise_3j_pct,
            remise_7j_pct=item.remise_7j_pct,
            forfait_weekend=item.forfait_weekend,
        )
        return self.repo.add(
            data,
            borrower_id=borrower_id,
            prix_total_fige=prix_total_fige,
            detail_tarification=detail_tarification,
        )

    def cancel_reservation(
        self, reservation_id: int, user_id: int | None = None
    ) -> Reservation:
        reservation, item = self._get_reservation_with_locked_item(reservation_id)

        if user_id is not None:
            is_borrower = reservation.borrower_id == user_id
            is_owner = item is not None and item.owner_id == user_id
            if not (is_borrower or is_owner):
                raise ForbiddenError(
                    "Seul l'emprunteur ou le propriétaire de l'objet peut annuler cette réservation"
                )

        if reservation.statut == "annulee":
            raise ConflictError("Cette réservation est déjà annulée")
        notify_followers = reservation.statut == "active"
        cancelled = self.repo.cancel(reservation)
        if notify_followers:
            AlerteService(self.db).notify_item_available(item.id)
        return cancelled

    def complete_reservation(
        self, reservation_id: int, user_id: int
    ) -> Reservation:
        reservation, item = self._get_reservation_with_locked_item(reservation_id)
        if item.owner_id != user_id:
            raise ForbiddenError(
                "Seul le propriétaire de l'objet peut clôturer cette réservation"
            )
        raise ConflictError(
            "La clôture doit être validée par le code PIN de restitution"
        )
        if reservation.statut != "active":
            raise ConflictError(
                "Seule une réservation active peut être clôturée"
            )

        reservation.statut = "terminee"
        self.db.flush()
        self.db.refresh(reservation)
        return reservation

    def _get_reservation_with_locked_item(
        self, reservation_id: int
    ) -> tuple[Reservation, Item]:
        reservation = self.repo.get(reservation_id)
        if reservation is None:
            raise NotFoundError(f"Réservation {reservation_id} introuvable")

        item = self.item_repo.get_for_update(reservation.item_id)
        if item is None:
            raise NotFoundError(f"Objet {reservation.item_id} introuvable")

        reservation = self.repo.get(reservation_id)
        if reservation is None:
            raise NotFoundError(f"Réservation {reservation_id} introuvable")
        self.db.refresh(reservation)
        return reservation, item
