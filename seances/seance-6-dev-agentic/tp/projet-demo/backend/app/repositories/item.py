from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.item import Item
from app.models.reservation import Reservation
from app.models.tag import Tag
from app.schemas.item import ItemCreate, ItemSort, ItemUpdate


class ItemRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, item_id: int) -> Item | None:
        stmt = (
            select(Item)
            .options(
                joinedload(Item.owner),
                selectinload(Item.categorie),
                selectinload(Item.tags),
            )
            .where(Item.id == item_id)
        )
        return self.db.scalar(stmt)

    def get_for_update(self, item_id: int) -> Item | None:
        stmt = (
            select(Item)
            .where(Item.id == item_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return self.db.scalar(stmt)

    def list(
        self,
        *,
        skip: int = 0,
        limit: int = 20,
        q: str | None = None,
        disponible: bool | None = None,
        owner_id: int | None = None,
        categorie_id: int | None = None,
        prix_min: Decimal | None = None,
        prix_max: Decimal | None = None,
        date_debut: date | None = None,
        date_fin: date | None = None,
        tri: ItemSort | None = None,
    ) -> list[Item]:
        stmt = select(Item).options(
            joinedload(Item.owner),
            selectinload(Item.categorie),
            selectinload(Item.tags),
        ).where(Item.suspendue.is_(False))
        if q:
            pattern = f"%{q}%"
            stmt = stmt.where(
                or_(
                    Item.titre.ilike(pattern),
                    Item.description.ilike(pattern),
                    Item.tags.any(Tag.nom.ilike(pattern)),
                )
            )
        if disponible is not None:
            stmt = stmt.where(Item.disponible == disponible)
        if owner_id is not None:
            stmt = stmt.where(Item.owner_id == owner_id)
        if categorie_id is not None:
            stmt = stmt.where(Item.categorie_id == categorie_id)
        if prix_min is not None:
            stmt = stmt.where(Item.tarif_jour >= prix_min)
        if prix_max is not None:
            stmt = stmt.where(Item.tarif_jour <= prix_max)
        if date_debut is not None and date_fin is not None:
            active_overlap = select(Reservation.id).where(
                Reservation.item_id == Item.id,
                Reservation.statut == "active",
                Reservation.date_debut < date_fin,
                Reservation.date_fin > date_debut,
            ).exists()
            stmt = stmt.where(~active_overlap)

        if tri == "prix_croissant":
            stmt = stmt.order_by(Item.tarif_jour.asc(), Item.id.asc())
        elif tri == "prix_decroissant":
            stmt = stmt.order_by(Item.tarif_jour.desc(), Item.id.asc())
        elif tri == "plus_recent":
            stmt = stmt.order_by(Item.created_at.desc(), Item.id.desc())
        else:
            stmt = stmt.order_by(Item.id.asc())
        stmt = stmt.offset(skip).limit(limit)
        return list(self.db.scalars(stmt).all())

    def add(self, data: ItemCreate, owner_id: int) -> Item:
        item = Item(
            **data.model_dump(exclude={"tags"}),
            owner_id=owner_id,
        )
        item.tags = self._get_or_create_tags(data.tags)
        self.db.add(item)
        self.db.flush()
        self.db.refresh(item)
        return self.get(item.id) or item

    def update(self, item: Item, data: ItemUpdate) -> Item:
        updates = data.model_dump(exclude_unset=True)
        tag_names = updates.pop("tags", None)
        for field, value in updates.items():
            setattr(item, field, value)
        if tag_names is not None:
            item.tags = self._get_or_create_tags(tag_names)
        self.db.flush()
        self.db.refresh(item)
        return self.get(item.id) or item

    def _get_or_create_tags(self, names: list[str]) -> list[Tag]:
        tags: list[Tag] = []
        for name in names:
            tag = self.db.scalar(select(Tag).where(Tag.nom == name))
            if tag is None:
                new_tag = Tag(nom=name)
                try:
                    with self.db.begin_nested():
                        self.db.add(new_tag)
                        self.db.flush()
                    tag = new_tag
                except IntegrityError:
                    tag = self.db.scalar(select(Tag).where(Tag.nom == name))
                    if tag is None:
                        raise
            tags.append(tag)
        return tags

    def delete(self, item: Item) -> None:
        self.db.delete(item)
        self.db.flush()