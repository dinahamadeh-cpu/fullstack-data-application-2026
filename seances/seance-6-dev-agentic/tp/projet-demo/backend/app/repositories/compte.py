from datetime import date
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.item import Item
from app.models.reservation import Reservation


class CompteRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_owned_items(self, user_id: int) -> list[Item]:
        stmt = (
            select(Item)
            .where(Item.owner_id == user_id)
            .order_by(Item.id.asc())
        )
        return list(self.db.scalars(stmt).all())

    def list_borrowed_reservations(
        self,
        user_id: int,
    ) -> list[Reservation]:
        stmt = (
            select(Reservation)
            .options(joinedload(Reservation.item))
            .where(Reservation.borrower_id == user_id)
            .order_by(
                Reservation.date_debut.desc(),
                Reservation.id.desc(),
            )
        )
        return list(self.db.scalars(stmt).all())

    def list_personal_history(
        self,
        user_id: int,
    ) -> list[tuple[Reservation, Item]]:
        stmt = (
            select(Reservation, Item)
            .join(Item, Item.id == Reservation.item_id)
            .where(
                or_(
                    Reservation.borrower_id == user_id,
                    Item.owner_id == user_id,
                )
            )
            .order_by(
                Reservation.date_debut.desc(),
                Reservation.id.desc(),
            )
        )
        return [
            (reservation, item)
            for reservation, item in self.db.execute(stmt).all()
        ]

    def occupied_days_by_item(
        self,
        user_id: int,
        window_start: date,
        window_end: date,
    ) -> dict[int, int]:
        stmt = (
            select(
                Reservation.item_id,
                Reservation.date_debut,
                Reservation.date_fin,
            )
            .join(Item, Item.id == Reservation.item_id)
            .where(
                Item.owner_id == user_id,
                Reservation.statut.in_(("active", "terminee")),
                Reservation.date_debut < window_end,
                Reservation.date_fin > window_start,
            )
            .order_by(
                Reservation.item_id.asc(),
                Reservation.date_debut.asc(),
                Reservation.date_fin.asc(),
            )
        )

        occupied: dict[int, list[tuple[date, date]]] = {}
        for item_id, date_debut, date_fin in self.db.execute(stmt).all():
            clipped_start = max(date_debut, window_start)
            clipped_end = min(date_fin, window_end)
            if clipped_start < clipped_end:
                occupied.setdefault(item_id, []).append(
                    (clipped_start, clipped_end)
                )

        result: dict[int, int] = {}
        for item_id, intervals in occupied.items():
            merged: list[tuple[date, date]] = []
            for interval_start, interval_end in intervals:
                if not merged or interval_start > merged[-1][1]:
                    merged.append((interval_start, interval_end))
                elif interval_end > merged[-1][1]:
                    merged[-1] = (merged[-1][0], interval_end)
            result[item_id] = sum(
                (interval_end - interval_start).days
                for interval_start, interval_end in merged
            )
        return result

    def completed_financials(
        self,
        user_id: int,
    ) -> tuple[Decimal, Decimal, int]:
        owner_totals = self.db.execute(
            select(
                func.coalesce(
                    func.sum(Reservation.prix_total_fige),
                    Decimal("0.00"),
                ),
            )
            .join(Item, Item.id == Reservation.item_id)
            .where(
                Item.owner_id == user_id,
                Reservation.statut == "terminee",
            )
        ).one()
        borrower_totals = self.db.execute(
            select(
                func.coalesce(
                    func.sum(Reservation.prix_total_fige),
                    Decimal("0.00"),
                ),
            ).where(
                Reservation.borrower_id == user_id,
                Reservation.statut == "terminee",
            )
        ).one()

        missing_count = self.db.execute(
            select(func.count(Reservation.id))
            .join(Item, Item.id == Reservation.item_id)
            .where(
                or_(
                    Reservation.borrower_id == user_id,
                    Item.owner_id == user_id,
                ),
                Reservation.statut == "terminee",
                Reservation.prix_total_fige.is_(None),
            )
        ).scalar_one()

        revenus = owner_totals[0]
        depenses = borrower_totals[0]
        return (
            revenus,
            depenses,
            int(missing_count),
        )
