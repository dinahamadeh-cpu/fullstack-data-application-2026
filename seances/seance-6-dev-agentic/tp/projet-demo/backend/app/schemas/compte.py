from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


class ObjetPreteRead(BaseModel):
    id: int
    titre: str
    taux_occupation: Decimal


class EmpruntRead(BaseModel):
    id: int
    item_id: int
    item_titre: str
    date_debut: date
    date_fin: date
    prix_total_fige: Decimal | None
    statut: Literal["active", "annulee", "terminee", "litige"]


class BilanCompteRead(BaseModel):
    revenus: Decimal
    depenses: Decimal
    incomplet: bool


class TableauBordCompteRead(BaseModel):
    objets_pretes: list[ObjetPreteRead]
    emprunts_actifs: list[EmpruntRead]
    emprunts_passes: list[EmpruntRead]
    emprunts_annules: list[EmpruntRead]
    bilan: BilanCompteRead
