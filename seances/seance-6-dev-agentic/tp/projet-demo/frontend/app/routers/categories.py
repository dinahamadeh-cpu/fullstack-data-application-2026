from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse

from app.api_client import ApiError, api_client
from app.deps import TokenDep
from app.templating import templates

router = APIRouter()

_SUCCESS_MESSAGES = {
    "created": "Catégorie créée.",
    "updated": "Catégorie modifiée.",
    "deleted": "Catégorie supprimée. Les annonces associées sont conservées.",
}


@router.get("/admin/categories")
def categories_page(
    request: Request,
    token: TokenDep,
    message: str | None = None,
):
    denied = _require_admin(request, token)
    if denied is not None:
        return denied
    return _render_categories(
        request,
        categories=api_client.list_categories(),
        message=_SUCCESS_MESSAGES.get(message or ""),
    )


@router.post("/admin/categories")
def create_category(
    request: Request,
    token: TokenDep,
    nom: Annotated[str, Form()],
):
    denied = _require_admin(request, token)
    if denied is not None:
        return denied
    try:
        api_client.create_category({"nom": nom}, token=token)
    except ApiError as exc:
        if exc.status_code in (400, 403, 409, 422):
            return _render_categories(
                request,
                categories=api_client.list_categories(),
                erreurs=exc.messages(),
                saisie_nom=nom,
                status_code=exc.status_code,
            )
        raise
    return RedirectResponse("/admin/categories?message=created", status_code=303)


@router.post("/admin/categories/{category_id}/modifier")
def update_category(
    request: Request,
    category_id: int,
    token: TokenDep,
    nom: Annotated[str, Form()],
):
    denied = _require_admin(request, token)
    if denied is not None:
        return denied
    try:
        api_client.update_category(
            category_id,
            {"nom": nom},
            token=token,
        )
    except ApiError as exc:
        if exc.status_code in (403, 404, 409, 422):
            return _render_categories(
                request,
                categories=api_client.list_categories(),
                erreurs=exc.messages(),
                saisie_id=category_id,
                saisie_nom=nom,
                status_code=exc.status_code,
            )
        raise
    return RedirectResponse("/admin/categories?message=updated", status_code=303)


@router.post("/admin/categories/{category_id}/supprimer")
def delete_category(
    request: Request,
    category_id: int,
    token: TokenDep,
):
    denied = _require_admin(request, token)
    if denied is not None:
        return denied
    try:
        api_client.delete_category(category_id, token=token)
    except ApiError as exc:
        if exc.status_code in (403, 404):
            return _render_categories(
                request,
                categories=api_client.list_categories(),
                erreurs=exc.messages(),
                status_code=exc.status_code,
            )
        raise
    return RedirectResponse("/admin/categories?message=deleted", status_code=303)


def _require_admin(request: Request, token: str | None):
    if not token:
        return RedirectResponse(
            url="/connexion?suivant=/admin/categories",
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


def _render_categories(
    request: Request,
    *,
    categories: list[dict],
    message: str | None = None,
    erreurs: list[str] | None = None,
    saisie_nom: str = "",
    saisie_id: int | None = None,
    status_code: int = 200,
):
    return templates.TemplateResponse(
        request,
        "categories/list.html",
        {
            "categories": categories,
            "erreurs": erreurs or [],
            "message": message,
            "saisie_id": saisie_id,
            "saisie_nom": saisie_nom,
        },
        status_code=status_code,
    )
