from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.schemas.category import CategoryRead


TagName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=50),
]
ItemSort = Literal["prix_croissant", "prix_decroissant", "plus_recent"]

def _validate_discount_order(
    remise_3j_pct: Decimal | None,
    remise_7j_pct: Decimal | None,
) -> None:
    if (
        remise_3j_pct is not None
        and remise_7j_pct is not None
        and remise_7j_pct < remise_3j_pct
    ):
        raise ValueError(
            "La remise 7 jours doit être supérieure ou égale à la remise 3 jours"
        )


def _normalize_tags(tags: list[str]) -> list[str]:
    normalized_tags: list[str] = []
    seen: set[str] = set()
    for tag in tags:
        normalized = tag.lower()
        if len(normalized) > 50:
            raise ValueError("Un tag ne peut pas dépasser 50 caractères")
        if normalized not in seen:
            seen.add(normalized)
            normalized_tags.append(normalized)
    if len(normalized_tags) > 10:
        raise ValueError("Une annonce ne peut pas contenir plus de 10 tags")
    return normalized_tags


class OwnerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    display_name: str


class ItemCreate(BaseModel):
    titre: str = Field(min_length=1, max_length=120)
    description: str | None = None
    tarif_jour: Decimal = Field(gt=0, max_digits=8, decimal_places=2)
    remise_3j_pct: Decimal | None = Field(
        default=None, ge=0, lt=100, max_digits=5, decimal_places=2
    )
    remise_7j_pct: Decimal | None = Field(
        default=None, ge=0, lt=100, max_digits=5, decimal_places=2
    )
    forfait_weekend: Decimal | None = Field(
        default=None, gt=0, max_digits=8, decimal_places=2
    )
    disponible: bool = True
    categorie_id: int | None = Field(default=None, ge=1)
    tags: list[TagName] = Field(default_factory=list)

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, tags: list[str]) -> list[str]:
        return _normalize_tags(tags)

    @model_validator(mode="after")
    def check_discount_order(self) -> "ItemCreate":
        _validate_discount_order(self.remise_3j_pct, self.remise_7j_pct)
        return self


class ItemUpdate(BaseModel):
    titre: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = None
    tarif_jour: Decimal | None = Field(default=None, gt=0, max_digits=8, decimal_places=2)
    remise_3j_pct: Decimal | None = Field(
        default=None, ge=0, lt=100, max_digits=5, decimal_places=2
    )
    remise_7j_pct: Decimal | None = Field(
        default=None, ge=0, lt=100, max_digits=5, decimal_places=2
    )
    forfait_weekend: Decimal | None = Field(
        default=None, gt=0, max_digits=8, decimal_places=2
    )
    disponible: bool | None = None
    categorie_id: int | None = Field(default=None, ge=1)
    tags: list[TagName] = Field(default_factory=list)

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, tags: list[str]) -> list[str]:
        return _normalize_tags(tags)


class TagRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nom: str

    @model_validator(mode="after")
    def check_discount_order(self) -> "ItemUpdate":
        _validate_discount_order(self.remise_3j_pct, self.remise_7j_pct)
        return self


class ItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    titre: str
    description: str | None
    tarif_jour: Decimal
    remise_3j_pct: Decimal | None = None
    remise_7j_pct: Decimal | None = None
    forfait_weekend: Decimal | None = None
    disponible: bool
    created_at: datetime
    categorie: CategoryRead | None
    tags: list[TagRead]
    owner: OwnerRead


class ItemSearch(BaseModel):
    skip: int = Field(default=0, ge=0)
    limit: int = Field(default=20, ge=1, le=100)
    q: str | None = None
    disponible: bool | None = None
    owner_id: int | None = Field(default=None, ge=1)
    categorie_id: int | None = Field(default=None, ge=1)
    prix_min: Decimal | None = Field(default=None, ge=0, max_digits=8, decimal_places=2)
    prix_max: Decimal | None = Field(default=None, ge=0, max_digits=8, decimal_places=2)
    date_debut: date | None = None
    date_fin: date | None = None
    tri: ItemSort | None = None

    @model_validator(mode="after")
    def validate_filters(self) -> "ItemSearch":
        if (
            self.prix_min is not None
            and self.prix_max is not None
            and self.prix_min > self.prix_max
        ):
            raise ValueError(
                "Le prix minimal doit être inférieur ou égal au prix maximal"
            )
        if (self.date_debut is None) != (self.date_fin is None):
            raise ValueError("Les deux dates doivent être renseignées ensemble")
        if (
            self.date_debut is not None
            and self.date_fin is not None
            and self.date_fin <= self.date_debut
        ):
            raise ValueError(
                "La date de fin doit être postérieure à la date de début"
            )
        return self