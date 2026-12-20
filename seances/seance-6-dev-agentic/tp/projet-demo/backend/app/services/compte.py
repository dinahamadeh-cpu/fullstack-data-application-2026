import csv
import io
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.repositories.compte import CompteRepository
from app.schemas.compte import (
    BilanCompteRead,
    EmpruntRead,
    ObjetPreteRead,
    TableauBordCompteRead,
)


class CompteService:
    def __init__(self, db: Session) -> None:
        self.repo = CompteRepository(db)

    def get_dashboard(self, user_id: int) -> TableauBordCompteRead:
        today = date.today()
        window_start = today - timedelta(days=29)
        window_end = today + timedelta(days=1)
        occupied_days = self.repo.occupied_days_by_item(
            user_id,
            window_start,
            window_end,
        )
        objets_pretes = [
            ObjetPreteRead(
                id=item.id,
                titre=item.titre,
                taux_occupation=(
                    Decimal(occupied_days.get(item.id, 0))
                    * Decimal("100")
                    / Decimal("30")
                ),
            )
            for item in self.repo.list_owned_items(user_id)
        ]

        emprunts_actifs: list[EmpruntRead] = []
        emprunts_passes: list[EmpruntRead] = []
        emprunts_annules: list[EmpruntRead] = []
        for reservation in self.repo.list_borrowed_reservations(user_id):
            emprunt = EmpruntRead(
                id=reservation.id,
                item_id=reservation.item_id,
                item_titre=reservation.item.titre,
                date_debut=reservation.date_debut,
                date_fin=reservation.date_fin,
                prix_total_fige=reservation.prix_total_fige,
                statut=reservation.statut,
            )
            if reservation.statut in ("active", "litige"):
                emprunts_actifs.append(emprunt)
            elif reservation.statut == "terminee":
                emprunts_passes.append(emprunt)
            elif reservation.statut == "annulee":
                emprunts_annules.append(emprunt)

        revenus, depenses, montants_manquants = (
            self.repo.completed_financials(user_id)
        )
        return TableauBordCompteRead(
            objets_pretes=objets_pretes,
            emprunts_actifs=emprunts_actifs,
            emprunts_passes=emprunts_passes,
            emprunts_annules=emprunts_annules,
            bilan=BilanCompteRead(
                revenus=revenus,
                depenses=depenses,
                incomplet=montants_manquants > 0,
            ),
        )

    def export_history_csv(self, user_id: int) -> str:
        output = io.StringIO(newline="")
        writer = csv.writer(output, lineterminator="\r\n")
        writer.writerow(
            (
                "reservation_id",
                "role",
                "objet",
                "date_debut",
                "date_fin",
                "statut",
                "prix_total_fige",
            )
        )

        for reservation, item in self.repo.list_personal_history(user_id):
            role = (
                "emprunteur"
                if reservation.borrower_id == user_id
                else "preteur"
            )
            writer.writerow(
                (
                    reservation.id,
                    self._neutralize_csv_text(role),
                    self._neutralize_csv_text(item.titre),
                    reservation.date_debut.isoformat(),
                    reservation.date_fin.isoformat(),
                    self._neutralize_csv_text(reservation.statut),
                    (
                        format(reservation.prix_total_fige, "f")
                        if reservation.prix_total_fige is not None
                        else ""
                    ),
                )
            )

        return output.getvalue()

    @staticmethod
    def _neutralize_csv_text(value: str) -> str:
        if value.startswith(("=", "+", "-", "@", "\t", "\r")):
            return f"'{value}"
        return value
