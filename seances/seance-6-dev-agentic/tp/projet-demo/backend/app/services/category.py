from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.category import Category
from app.repositories.category import CategoryRepository
from app.schemas.category import CategoryCreate, CategoryUpdate


class CategoryService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = CategoryRepository(db)

    def list_categories(self) -> list[Category]:
        return self.repo.list()

    def create_category(self, data: CategoryCreate) -> Category:
        name, normalized_name = self._normalize_name(data.nom)
        if self.repo.get_by_normalized_name(normalized_name) is not None:
            raise ConflictError("Une catégorie porte déjà ce nom")

        try:
            with self.db.begin_nested():
                return self.repo.add(name=name, normalized_name=normalized_name)
        except IntegrityError as exc:
            raise ConflictError("Une catégorie porte déjà ce nom") from exc

    def update_category(
        self,
        category_id: int,
        data: CategoryUpdate,
    ) -> Category:
        category = self._get_category(category_id)
        name, normalized_name = self._normalize_name(data.nom)
        if (
            self.repo.get_by_normalized_name(
                normalized_name,
                exclude_category_id=category.id,
            )
            is not None
        ):
            raise ConflictError("Une catégorie porte déjà ce nom")

        try:
            with self.db.begin_nested():
                return self.repo.update(
                    category,
                    name=name,
                    normalized_name=normalized_name,
                )
        except IntegrityError as exc:
            raise ConflictError("Une catégorie porte déjà ce nom") from exc

    def delete_category(self, category_id: int) -> None:
        category = self._get_category(category_id)
        self.repo.delete(category)

    def _get_category(self, category_id: int) -> Category:
        category = self.repo.get(category_id)
        if category is None:
            raise NotFoundError(f"Catégorie {category_id} introuvable")
        return category

    @staticmethod
    def _normalize_name(name: str) -> tuple[str, str]:
        display_name = name.strip()
        return display_name, display_name.lower()
