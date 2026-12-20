from datetime import date
from typing import Annotated, Any, Optional
from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.api_client import ApiError, api_client
from app.deps import TokenDep
from app.templating import templates

router = APIRouter()


@router.get("/items", response_class=HTMLResponse)
def list_items_page(request: Request):
    filter_names = (
        "q",
        "categorie_id",
        "prix_min",
        "prix_max",
        "date_debut",
        "date_fin",
        "tri",
    )
    filters = {
        name: request.query_params.get(name, "")
        for name in filter_names
    }
    search_params = {
        name: value for name, value in filters.items() if value != ""
    }
    categories = api_client.list_categories()
    erreurs: list[str] = []
    status_code = 200
    try:
        items = api_client.list_items(**search_params)
    except ApiError as exc:
        if exc.status_code not in (404, 422):
            raise
        erreurs = exc.messages()
        items = []
        status_code = exc.status_code

    return templates.TemplateResponse(
        request,
        "items/list.html",
        {
            "items": items,
            "categories": categories,
            "filters": filters,
            "recherche_effectuee": bool(search_params),
            "erreurs": erreurs,
        },
        status_code=status_code,
    )


@router.get("/items/new", response_class=HTMLResponse)
def new_item_page(request: Request, token: TokenDep):
    if not token:
        return RedirectResponse(url="/connexion?suivant=/items/new", status_code=303)
    return _render_item_form(request, categories=api_client.list_categories())


def load_item_detail_context(
    item_id: int,
    token: str | None,
    *,
    date_debut: date | None = None,
    date_fin: date | None = None,
    erreurs_signalement: list[str] | None = None,
    saisie_signalement: dict[str, str] | None = None,
) -> dict[str, Any]:
    item = api_client.get_item(item_id)
    avis = api_client.get_item_avis(item_id)
    reservations: list[dict[str, Any]] = []
    current_user_id = None
    current_user_role = None
    favori = None
    messages_non_lus: dict[int, int] = {}
    etats_des_lieux: dict[int, dict[str, Any]] = {}
    prolongations_par_reservation: dict[int, list[dict[str, Any]]] = {}
    passations: dict[int, dict[str, Any]] = {}

    if token:
        try:
            current_user = api_client.get_me(token)
            current_user_id = current_user["id"]
            current_user_role = current_user.get("role")
        except ApiError as exc:
            if exc.status_code != 401:
                raise
        else:
            try:
                owner_id = item["owner"]["id"]
                if current_user_id != owner_id:
                    favori = next(
                        (
                            entry
                            for entry in api_client.list_favoris(token=token)
                            if entry["item"]["id"] == item_id
                        ),
                        None,
                    )
                reservations = api_client.list_item_reservations(
                    item_id, token=token
                )
                can_access_message_count = current_user_role == "admin" or (
                    current_user_id == owner_id
                    or any(
                        current_user_id == reservation["borrower_id"]
                        for reservation in reservations
                    )
                )
                if can_access_message_count:
                    messages_non_lus = {
                        entry["reservation_id"]: entry["nombre_non_lus"]
                        for entry in api_client.list_unread_message_counts(
                            item_id,
                            token=token,
                        )
                    }
                for reservation in reservations:
                    is_owner = current_user_id == owner_id
                    is_borrower = current_user_id == reservation["borrower_id"]
                    if not (is_owner or is_borrower):
                        continue
                    etats_des_lieux[reservation["id"]] = (
                        api_client.get_etats_des_lieux(
                            reservation["id"],
                            token=token,
                        )
                    )
                    prolongations_par_reservation[reservation["id"]] = (
                        api_client.list_prolongations(
                            reservation["id"],
                            token=token,
                        )
                    )
                    if reservation["statut"] == "active":
                        passations[reservation["id"]] = (
                            api_client.get_passation(
                                reservation["id"],
                                token=token,
                            )
                        )
            except ApiError as exc:
                if exc.status_code != 401:
                    raise
                reservations = []
                etats_des_lieux = {}
                prolongations_par_reservation = {}
                passations = {}
                current_user_id = None
                current_user_role = None
                favori = None
                messages_non_lus = {}

    avis_reservation_ids = {
        entry["reservation_id"] for entry in avis["avis"]
    }
    context = {
        "item": item,
        "avis": avis,
        "avis_reservation_ids": avis_reservation_ids,
        "reservations": reservations,
        "current_user_id": current_user_id,
        "current_user_role": current_user_role,
        "messages_non_lus": messages_non_lus,
        "favori": favori,
        "etats_des_lieux": etats_des_lieux,
        "prolongations_par_reservation": prolongations_par_reservation,
        "passations": passations,
        "date_debut": date_debut,
        "date_fin": date_fin,
        "estimation_tarif": None,
        "erreurs_estimation": [],
        "erreurs_signalement": erreurs_signalement or [],
        "saisie_signalement": saisie_signalement or {},
    }
    if date_debut is not None and date_fin is not None:
        try:
            context["estimation_tarif"] = api_client.estimate_item(
                item_id,
                date_debut,
                date_fin,
            )
        except ApiError as exc:
            if exc.status_code != 422:
                raise
            context["erreurs_estimation"] = exc.messages()
    return context


@router.post("/items/{item_id}/signaler")
def create_signalement_action(
    request: Request,
    item_id: int,
    token: TokenDep,
    motif: Annotated[str, Form()],
    commentaire: Annotated[str, Form()],
):
    target = f"/items/{item_id}"
    if not token:
        return RedirectResponse(
            url=f"/connexion?suivant={target}",
            status_code=303,
        )

    try:
        api_client.create_signalement(
            item_id,
            motif=motif,
            commentaire=commentaire,
            token=token,
        )
    except ApiError as exc:
        if exc.status_code == 401:
            return RedirectResponse(
                url=f"/connexion?suivant={target}",
                status_code=303,
            )
        if exc.status_code == 404:
            return _render_item_error(request, exc.messages(), exc.status_code)
        if exc.status_code in (403, 409, 422):
            context = load_item_detail_context(
                item_id,
                token,
                erreurs_signalement=exc.messages(),
                saisie_signalement={
                    "motif": motif,
                    "commentaire": commentaire,
                },
            )
            return templates.TemplateResponse(
                request,
                "items/detail.html",
                context,
                status_code=exc.status_code,
            )
        raise

    return RedirectResponse(
        url=f"{target}?signalement=ok",
        status_code=303,
    )


def _optional_tariff_value(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


@router.post("/items")
def create_item_action(
    request: Request,
    token: TokenDep,
    titre: Annotated[str, Form()],
    tarif_jour: Annotated[str, Form()],
    description: Annotated[str | None, Form()] = None,
    disponible: Annotated[bool, Form()] = False,
    categorie_id: Annotated[str, Form()] = "",
    tags: Annotated[str, Form()] = "",
    remise_3j_pct: Annotated[str | None, Form()] = None,
    remise_7j_pct: Annotated[str | None, Form()] = None,
    forfait_weekend: Annotated[str | None, Form()] = None,
):
    if not token:
        return RedirectResponse(url="/connexion?suivant=/items/new", status_code=303)
    saisie = _item_form_values(
        titre,
        description,
        tarif_jour,
        disponible,
        categorie_id,
        tags,
    )
    saisie.update({
        "remise_3j_pct": _optional_tariff_value(remise_3j_pct),
        "remise_7j_pct": _optional_tariff_value(remise_7j_pct),
        "forfait_weekend": _optional_tariff_value(forfait_weekend),
    })
    payload = {
        **_item_payload(saisie),
        "remise_3j_pct": saisie["remise_3j_pct"],
        "remise_7j_pct": saisie["remise_7j_pct"],
        "forfait_weekend": saisie["forfait_weekend"],
    }
    try:
        new_item = api_client.create_item(payload, token=token)
    except ApiError as exc:
        if exc.status_code == 401:
            return RedirectResponse(
                url="/connexion?suivant=/items/new",
                status_code=303,
            )
        if exc.status_code == 422:
            return _render_item_form(
                request,
                categories=api_client.list_categories(),
                erreurs=exc.messages(),
                saisie=saisie,
                status_code=exc.status_code,
            )
        raise

    return RedirectResponse(f"/items/{new_item['id']}", status_code=303)


@router.get("/items/{item_id}/modifier", response_class=HTMLResponse)
def edit_item_page(request: Request, item_id: int, token: TokenDep):
    target = f"/items/{item_id}/modifier"
    if not token:
        return RedirectResponse(
            url=f"/connexion?suivant={target}",
            status_code=303,
        )
    try:
        item = api_client.get_item(item_id)
        current_user = api_client.get_me(token)
    except ApiError as exc:
        if exc.status_code == 401:
            return RedirectResponse(
                url=f"/connexion?suivant={target}",
                status_code=303,
            )
        if exc.status_code == 404:
            return _render_item_error(request, exc.messages(), exc.status_code)
        raise

    if current_user["id"] != item["owner"]["id"]:
        return _render_item_error(
            request,
            ["Seul le propriétaire peut modifier cette annonce."],
            403,
        )

    return _render_item_form(
        request,
        item=item,
        categories=api_client.list_categories(),
    )


@router.post("/items/{item_id}/modifier")
def edit_item_action(
    request: Request,
    item_id: int,
    token: TokenDep,
    titre: Annotated[str, Form()],
    tarif_jour: Annotated[str, Form()],
    description: Annotated[str | None, Form()] = None,
    disponible: Annotated[bool, Form()] = False,
    categorie_id: Annotated[str, Form()] = "",
    tags: Annotated[str, Form()] = "",
):
    target = f"/items/{item_id}/modifier"
    if not token:
        return RedirectResponse(
            url=f"/connexion?suivant={target}",
            status_code=303,
        )
    saisie = _item_form_values(
        titre,
        description,
        tarif_jour,
        disponible,
        categorie_id,
        tags,
    )
    try:
        updated_item = api_client.update_item(
            item_id,
            _item_payload(saisie),
            token=token,
        )
    except ApiError as exc:
        if exc.status_code == 401:
            return RedirectResponse(
                url=f"/connexion?suivant={target}",
                status_code=303,
            )
        if exc.status_code in (403, 404):
            return _render_item_error(request, exc.messages(), exc.status_code)
        if exc.status_code == 422:
            return _render_item_form(
                request,
                item=api_client.get_item(item_id),
                categories=api_client.list_categories(),
                erreurs=exc.messages(),
                saisie=saisie,
                status_code=exc.status_code,
            )
        raise

    return RedirectResponse(f"/items/{updated_item['id']}", status_code=303)


@router.get("/items/{item_id}", response_class=HTMLResponse)
def item_detail_page(
    request: Request,
    item_id: int,
    token: TokenDep,
    date_debut: date | None = None,
    date_fin: date | None = None,
):
    context = load_item_detail_context(
        item_id,
        token,
        date_debut=date_debut,
        date_fin=date_fin,
    )
    return templates.TemplateResponse(
        request,
        "items/detail.html",
        context,
        status_code=422 if context["erreurs_estimation"] else 200,
    )


def _render_item_form(
    request: Request,
    *,
    categories: list[dict[str, Any]],
    item: dict[str, Any] | None = None,
    erreurs: list[str] | None = None,
    saisie: dict[str, Any] | None = None,
    status_code: int = 200,
):
    return templates.TemplateResponse(
        request,
        "items/form.html",
        {
            "categories": categories,
            "edition": item is not None,
            "erreurs": erreurs or [],
            "item": item,
            "saisie": saisie,
        },
        status_code=status_code,
    )


def _render_item_error(
    request: Request,
    messages: list[str],
    status_code: int,
):
    return templates.TemplateResponse(
        request,
        "erreur.html",
        {"message": "; ".join(messages)},
        status_code=status_code,
    )


def _item_form_values(
    titre: str,
    description: str | None,
    tarif_jour: str,
    disponible: bool,
    categorie_id: str,
    tags: str,
) -> dict[str, Any]:
    return {
        "titre": titre,
        "description": description,
        "tarif_jour": tarif_jour,
        "disponible": disponible,
        "categorie_id": categorie_id,
        "tags": tags,
    }


def _item_payload(saisie: dict[str, Any]) -> dict[str, Any]:
    category_value = saisie["categorie_id"]
    categorie_id: int | str | None = (
        int(category_value) if category_value.isdecimal() else category_value or None
    )

    return {
        "titre": saisie["titre"],
        "description": saisie["description"] or None,
        "tarif_jour": saisie["tarif_jour"],
        "disponible": saisie["disponible"],
        "categorie_id": categorie_id,
        "tags": [
            tag.strip()
            for tag in saisie["tags"].split(",")
            if tag.strip()
        ],
    }


build_item_detail_context = load_item_detail_context