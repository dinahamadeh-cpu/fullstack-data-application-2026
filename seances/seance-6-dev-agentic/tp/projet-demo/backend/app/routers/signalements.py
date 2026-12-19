from typing import Annotated

from fastapi import APIRouter, Path, Query, status

from app.api.deps import AdminUser, CurrentUser, DbSession
from app.schemas.signalement import (
    SignalementCreate,
    SignalementDecisionCreate,
    SignalementRead,
    SignalementStatut,
)
from app.services.signalement import SignalementService

router = APIRouter(tags=["signalements"])


@router.post(
    "/items/{item_id}/signalements",
    response_model=SignalementRead,
    status_code=status.HTTP_201_CREATED,
)
def create_signalement(
    payload: SignalementCreate,
    db: DbSession,
    current_user: CurrentUser,
    item_id: int = Path(ge=1),
) -> SignalementRead:
    return SignalementService(db).create_signalement(
        item_id=item_id,
        reporter_id=current_user.id,
        motif=payload.motif,
        commentaire=payload.commentaire,
    )


@router.get("/signalements", response_model=list[SignalementRead])
def list_signalements(
    db: DbSession,
    _: AdminUser,
    statut: Annotated[SignalementStatut | None, Query()] = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
) -> list[SignalementRead]:
    return SignalementService(db).list_signalements(
        statut=statut,
        skip=skip,
        limit=limit,
    )


@router.patch(
    "/signalements/{signalement_id}/traiter",
    response_model=SignalementRead,
)
def traiter_signalement(
    payload: SignalementDecisionCreate,
    db: DbSession,
    _: AdminUser,
    signalement_id: int = Path(ge=1),
) -> SignalementRead:
    return SignalementService(db).traiter_signalement(
        signalement_id,
        decision=payload.decision,
        suspendre_annonce=payload.suspendre_annonce,
    )
