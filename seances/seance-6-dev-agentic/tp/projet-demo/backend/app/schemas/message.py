from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MessageCreate(BaseModel):
    contenu: str = Field(min_length=1, max_length=1000)

    @field_validator("contenu", mode="before")
    @classmethod
    def strip_contenu(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reservation_id: int
    auteur_id: int
    contenu: str
    created_at: datetime
    lu_at: datetime | None


class MessageUnreadCount(BaseModel):
    reservation_id: int
    nombre_non_lus: int = Field(ge=0)
