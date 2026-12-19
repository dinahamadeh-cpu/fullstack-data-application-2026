from typing import Annotated

from fastapi import APIRouter, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.api_client import ApiError, api_client
from app.deps import TokenDep, require_admin
from app.templating import templates

router = APIRouter()

_SUCCESS_MESSAGES = {
    "traite": "Le signalement a été traité.",
}


@router.get("/admin/signalements", response_class=HTMLResponse)
def signalements_page(
    request: Request,
    token: TokenDep,
    message: str | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
):
    denied = require_admin(request, token, "/admin/signalements")
    if denied is not None:
        return denied
    signalements = api_client.list_signalements(
        token=token,
        skip=skip,
        limit=limit,
    )
    return _render_signalements(
        request,
        signalements=signalements,
        message=_SUCCESS_MESSAGES.get(message or ""),
        skip=skip,
        limit=limit,
        has_previous=skip > 0,
        has_next=len(signalements) == limit,
    )


@router.post("/admin/signalements/{signalement_id}/traiter")
def traiter_signalement_action(
    request: Request,
    signalement_id: int,
    token: TokenDep,
    decision: Annotated[str, Form()],
    suspendre_annonce: Annotated[bool, Form()] = False,
):
    denied = require_admin(request, token, "/admin/signalements")
    if denied is not None:
        return denied

    try:
        api_client.traiter_signalement(
            signalement_id,
            decision=decision,
            suspendre_annonce=suspendre_annonce,
            token=token,
        )
    except ApiError as exc:
        if exc.status_code in (403, 404, 409, 422):
            return _render_signalements(
                request,
                signalements=api_client.list_signalements(token=token),
                erreurs=exc.messages(),
                status_code=exc.status_code,
            )
        raise

    return RedirectResponse(
        "/admin/signalements?message=traite",
        status_code=303,
    )


def _render_signalements(
    request: Request,
    *,
    signalements: list[dict],
    message: str | None = None,
    erreurs: list[str] | None = None,
    status_code: int = 200,
    skip: int = 0,
    limit: int = 20,
    has_previous: bool = False,
    has_next: bool = False,
):
    return templates.TemplateResponse(
        request,
        "signalements/list.html",
        {
            "signalements": signalements,
            "message": message,
            "erreurs": erreurs or [],
            "skip": skip,
            "limit": limit,
            "has_previous": has_previous,
            "has_next": has_next,
        },
        status_code=status_code,
    )
