from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    InvalidInputError,
    NotFoundError,
)
from app.models.signalement import Signalement
from app.repositories.item import ItemRepository
from app.repositories.signalement import SignalementRepository

MOTIFS_AUTORISES = frozenset(
    {"arnaque", "objet_interdit", "comportement", "autre"}
)
DECISIONS_AUTORISEES = frozenset({"valide", "rejete"})
STATUTS_AUTORISES = frozenset({"en_attente", *DECISIONS_AUTORISEES})
LONGUEUR_COMMENTAIRE_MAX = 500


class SignalementService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = SignalementRepository(db)
        self.item_repo = ItemRepository(db)

    def create_signalement(
        self,
        *,
        item_id: int,
        reporter_id: int,
        motif: str,
        commentaire: str,
    ) -> Signalement:
        item = self.item_repo.get_for_update(item_id)
        if item is None:
            raise NotFoundError(f"Annonce {item_id} introuvable")
        if item.owner_id == reporter_id:
            raise ForbiddenError("Vous ne pouvez pas signaler votre propre annonce")
        if motif not in MOTIFS_AUTORISES:
            raise InvalidInputError("Le motif de signalement n'est pas valide")
        if not isinstance(commentaire, str):
            raise InvalidInputError("Le commentaire est obligatoire")

        commentaire = commentaire.strip()
        if not commentaire or len(commentaire) > LONGUEUR_COMMENTAIRE_MAX:
            raise InvalidInputError(
                "Le commentaire doit contenir de 1 à 500 caractères"
            )

        if self.repo.get_by_reporter_and_item(reporter_id, item_id) is not None:
            raise ConflictError("Cette annonce a déjà été signalée par cet utilisateur")

        try:
            with self.db.begin_nested():
                return self.repo.add(
                    reporter_id=reporter_id,
                    item_id=item_id,
                    motif=motif,
                    commentaire=commentaire,
                )
        except IntegrityError as exc:
            diagnostic = getattr(exc.orig, "diag", None)
            if (
                getattr(diagnostic, "constraint_name", None)
                == "uq_signalements_reporter_item"
            ):
                raise ConflictError(
                    "Cette annonce a déjà été signalée par cet utilisateur"
                ) from exc
            raise

    def list_signalements(
        self,
        *,
        statut: str | None = None,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Signalement]:
        if statut is not None and statut not in STATUTS_AUTORISES:
            raise InvalidInputError("Le statut de signalement n'est pas valide")
        return self.repo.list(statut=statut, skip=skip, limit=limit)

    def traiter_signalement(
        self,
        signalement_id: int,
        *,
        decision: str,
        suspendre_annonce: bool = False,
    ) -> Signalement:
        if decision not in DECISIONS_AUTORISEES:
            raise InvalidInputError("La décision de modération n'est pas valide")
        if not isinstance(suspendre_annonce, bool):
            raise InvalidInputError("Le choix de suspension doit être booléen")
        if decision == "rejete" and suspendre_annonce:
            raise InvalidInputError(
                "Une annonce ne peut être suspendue que pour un signalement validé"
            )

        signalement = self.repo.get_for_update(signalement_id)
        if signalement is None:
            raise NotFoundError(f"Signalement {signalement_id} introuvable")
        if signalement.statut != "en_attente":
            raise ConflictError("Ce signalement a déjà été traité")

        if suspendre_annonce:
            item = self.item_repo.get_for_update(signalement.item_id)
            if item is None:
                raise NotFoundError(f"Annonce {signalement.item_id} introuvable")
            item.suspendue = True

        return self.repo.mark_processed(signalement, decision)

