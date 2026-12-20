from fastapi import APIRouter
from fastapi.responses import Response

from app.api.deps import CurrentUser, DbSession
from app.schemas.compte import TableauBordCompteRead
from app.services.compte import CompteService

router = APIRouter(prefix="/compte", tags=["compte"])


@router.get("/tableau-de-bord", response_model=TableauBordCompteRead)
def get_tableau_de_bord(
    db: DbSession,
    current_user: CurrentUser,
) -> TableauBordCompteRead:
    return CompteService(db).get_dashboard(current_user.id)


@router.get("/historique.csv", response_class=Response)
def export_historique(
    db: DbSession,
    current_user: CurrentUser,
) -> Response:
    return Response(
        content=CompteService(db).export_history_csv(current_user.id),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": (
                'attachment; filename="historique-reservations.csv"'
            ),
            "Cache-Control": "no-store",
        },
    )
