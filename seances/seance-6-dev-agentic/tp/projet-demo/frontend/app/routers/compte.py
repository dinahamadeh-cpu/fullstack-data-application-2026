from urllib.parse import quote

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse, Response

from app.api_client import api_client
from app.deps import TokenDep
from app.templating import templates

router = APIRouter()


def _login_redirect(target: str) -> RedirectResponse:
    return RedirectResponse(
        f"/connexion?suivant={quote(target, safe='/?=&')}",
        status_code=303,
    )


@router.get("/mon-compte")
def personal_dashboard(request: Request, token: TokenDep):
    if not token:
        return _login_redirect("/mon-compte")

    dashboard = api_client.get_personal_dashboard(token)
    return templates.TemplateResponse(
        request,
        "compte/dashboard.html",
        {"dashboard": dashboard},
    )


@router.get("/mon-compte/historique.csv")
def download_personal_history(token: TokenDep) -> Response:
    if not token:
        return _login_redirect("/mon-compte/historique.csv")

    content, headers = api_client.download_personal_history(token)
    return Response(content=content, headers=headers)
