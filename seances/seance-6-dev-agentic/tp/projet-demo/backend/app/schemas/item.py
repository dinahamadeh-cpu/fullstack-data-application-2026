from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator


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
    owner: OwnerRead