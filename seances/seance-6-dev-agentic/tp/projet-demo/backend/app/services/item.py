from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError, InvalidInputError, NotFoundError
from app.models.item import Item
from app.repositories.category import CategoryRepository
from app.repositories.item import ItemRepository
from app.schemas.item import ItemCreate, ItemUpdate, ItemSort
from app.services.alerte import AlerteService


class ItemService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = ItemRepository(db)
        self.category_repo = CategoryRepository(db)

    def get_item(self, item_id: int) -> Item:
        item = self.repo.get(item_id)
        if item is None:
            raise NotFoundError(f"Item {item_id} introuvable")
        return item

    def get_public_item(self, item_id: int) -> Item:
        item = self.repo.get(item_id)
        if item is None or item.suspendue:
            raise NotFoundError(f"Annonce {item_id} introuvable")
        return item

    def list_items(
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
        if categorie_id is not None:
            self._validate_category(categorie_id)
        return self.repo.list(
            skip=skip,
            limit=limit,
            q=q,
            disponible=disponible,
            owner_id=owner_id,
            categorie_id=categorie_id,
            prix_min=prix_min,
            prix_max=prix_max,
            date_debut=date_debut,
            date_fin=date_fin,
            tri=tri,
        )

    def create_item(self, data: ItemCreate, owner_id: int) -> Item:
        self._validate_category(data.categorie_id)
        return self.repo.add(data, owner_id=owner_id)

    def update_item(self, item_id: int, data: ItemUpdate, user_id: int) -> Item:
        item = self.repo.get_for_update(item_id)
        if item is None:
            raise NotFoundError(f"Item {item_id} introuvable")
        if item.owner_id != user_id:
            raise ForbiddenError("Vous n'êtes pas le propriétaire de cet objet")
        if "categorie_id" in data.model_fields_set:
            self._validate_category(data.categorie_id)

        updates = data.model_dump(exclude_unset=True)
        remise_3j_pct = updates.get("remise_3j_pct", item.remise_3j_pct)
        remise_7j_pct = updates.get("remise_7j_pct", item.remise_7j_pct)
        if (
            remise_3j_pct is not None
            and remise_7j_pct is not None
            and remise_7j_pct < remise_3j_pct
        ):
            raise InvalidInputError(
                "La remise 7 jours doit être supérieure ou égale à la remise 3 jours"
            )

        was_available = item.disponible
        updated_item = self.repo.update(item, data)
        if not was_available and updated_item.disponible:
            AlerteService(self.db).notify_item_available(item_id)
        return updated_item

    def delete_item(self, item_id: int, user_id: int) -> None:
        item = self.get_item(item_id)
        if item.owner_id != user_id:
            raise ForbiddenError("Vous n'êtes pas le propriétaire de cet objet")
        self.repo.delete(item)

    def _validate_category(self, category_id: int | None) -> None:
        if category_id is not None and self.category_repo.get(category_id) is None:
            raise NotFoundError(f"Catégorie {category_id} introuvable")