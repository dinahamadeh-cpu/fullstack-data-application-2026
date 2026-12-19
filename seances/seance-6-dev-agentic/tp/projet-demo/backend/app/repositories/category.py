from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.category import Category


class CategoryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list(self) -> list[Category]:
        stmt = select(Category).order_by(Category.nom_normalise, Category.id)
        return list(self.db.scalars(stmt).all())

    def get(self, category_id: int) -> Category | None:
        return self.db.get(Category, category_id)

    def get_by_normalized_name(
        self,
        normalized_name: str,
        *,
        exclude_category_id: int | None = None,
    ) -> Category | None:
        stmt = select(Category).where(Category.nom_normalise == normalized_name)
        if exclude_category_id is not None:
            stmt = stmt.where(Category.id != exclude_category_id)
        return self.db.scalar(stmt)

    def add(self, *, name: str, normalized_name: str) -> Category:
        category = Category(nom=name, nom_normalise=normalized_name)
        self.db.add(category)
        self.db.flush()
        self.db.refresh(category)
        return category

    def update(
        self,
        category: Category,
        *,
        name: str,
        normalized_name: str,
    ) -> Category:
        category.nom = name
        category.nom_normalise = normalized_name
        self.db.flush()
        self.db.refresh(category)
        return category

    def delete(self, category: Category) -> None:
        self.db.delete(category)
        self.db.flush()
