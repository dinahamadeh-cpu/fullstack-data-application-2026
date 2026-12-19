from fastapi import APIRouter, Path, status

from app.api.deps import AdminUser, DbSession
from app.schemas.category import CategoryCreate, CategoryRead, CategoryUpdate
from app.services.category import CategoryService

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[CategoryRead])
def list_categories(db: DbSession) -> list[CategoryRead]:
    return CategoryService(db).list_categories()


@router.post(
    "",
    response_model=CategoryRead,
    status_code=status.HTTP_201_CREATED,
)
def create_category(
    payload: CategoryCreate,
    db: DbSession,
    _: AdminUser,
) -> CategoryRead:
    return CategoryService(db).create_category(payload)


@router.patch("/{category_id}", response_model=CategoryRead)
def update_category(
    payload: CategoryUpdate,
    db: DbSession,
    _: AdminUser,
    category_id: int = Path(ge=1),
) -> CategoryRead:
    return CategoryService(db).update_category(category_id, payload)


@router.delete(
    "/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_category(
    db: DbSession,
    _: AdminUser,
    category_id: int = Path(ge=1),
) -> None:
    CategoryService(db).delete_category(category_id)
