from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.signalement import Signalement


class SignalementRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, signalement_id: int) -> Signalement | None:
        stmt = (
            select(Signalement)
            .options(
                joinedload(Signalement.reporter),
                joinedload(Signalement.item),
            )
            .where(Signalement.id == signalement_id)
        )
        return self.db.scalar(stmt)

    def get_for_update(self, signalement_id: int) -> Signalement | None:
        stmt = (
            select(Signalement)
            .where(Signalement.id == signalement_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return self.db.scalar(stmt)

    def get_by_reporter_and_item(
        self,
        reporter_id: int,
        item_id: int,
    ) -> Signalement | None:
        stmt = select(Signalement).where(
            Signalement.reporter_id == reporter_id,
            Signalement.item_id == item_id,
        )
        return self.db.scalar(stmt)

    def list(
        self,
        *,
        statut: str | None = None,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Signalement]:
        stmt = select(Signalement).options(
            joinedload(Signalement.reporter),
            joinedload(Signalement.item),
        )
        if statut is not None:
            stmt = stmt.where(Signalement.statut == statut)
        stmt = (
            stmt.order_by(Signalement.created_at.asc(), Signalement.id.asc())
            .offset(skip)
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())

    def add(
        self,
        *,
        reporter_id: int,
        item_id: int,
        motif: str,
        commentaire: str,
    ) -> Signalement:
        signalement = Signalement(
            reporter_id=reporter_id,
            item_id=item_id,
            motif=motif,
            commentaire=commentaire,
        )
        self.db.add(signalement)
        self.db.flush()
        self.db.refresh(signalement)
        return signalement

    def mark_processed(
        self,
        signalement: Signalement,
        statut: str,
    ) -> Signalement:
        signalement.statut = statut
        signalement.traite_at = func.now()
        self.db.flush()
        self.db.refresh(signalement)
        return signalement
