from typing import Annotated

from fastapi import Depends, Request
from fastapi.responses import RedirectResponse, Response

from app.api_client import api_client
from app.templating import templates


def get_token(request: Request) -> str | None:
    return request.cookies.get("access_token")


TokenDep = Annotated[str | None, Depends(get_token)]


def safe_redirect_target(suivant: str | None, default: str = "/items") -> str:
    """Vérifie que `suivant` est un chemin relatif interne au site (anti-open-redirect)."""
    if not suivant:
        return default
    if not suivant.startswith("/") or suivant.startswith("//") or "\\" in suivant:
        return default
    return suivant


def require_admin(
    request: Request,
    token: str | None,
    target: str,
) -> Response | None:
    if not token:
        return RedirectResponse(
            url=f"/connexion?suivant={target}",
            status_code=303,
        )
    user = api_client.get_me(token)
    if user["role"] != "admin":
        return templates.TemplateResponse(
            request,
            "erreur.html",
            {"message": "Cette page est réservée aux administrateurs."},
            status_code=403,
        )
    return None