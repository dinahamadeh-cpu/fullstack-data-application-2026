from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    StrictBool,
    StringConstraints,
    model_validator,
)


SignalementMotif = Literal[
    "arnaque",
    "objet_interdit",
    "comportement",
    "autre",
]
SignalementStatut = Literal["en_attente", "valide", "rejete"]
SignalementDecision = Literal["valide", "rejete"]
CommentaireSignalement = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=500),
]


class SignalementCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    motif: SignalementMotif
    commentaire: CommentaireSignalement


class SignalementDecisionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: SignalementDecision
    suspendre_annonce: StrictBool = False

    @model_validator(mode="after")
    def reject_cannot_suspend(self) -> "SignalementDecisionCreate":
        if self.decision == "rejete" and self.suspendre_annonce:
            raise ValueError(
                "Une annonce ne peut être suspendue que pour un signalement validé"
            )
        return self


class SignalementReporterRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    display_name: str


class SignalementItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    titre: str
    suspendue: bool


class SignalementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reporter: SignalementReporterRead
    item: SignalementItemRead
    motif: SignalementMotif
    commentaire: str
    statut: SignalementStatut
    created_at: datetime
    traite_at: datetime | None
