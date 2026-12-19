import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api_client import ApiClient, ApiError, api_client
from app.main import app

ITEM = {
    "id": 8,
    "titre": "Perceuse",
    "description": "Perceuse sans fil",
    "tarif_jour": "12.00",
    "disponible": True,
    "categorie": None,
    "tags": [],
    "owner": {"id": 2, "display_name": "Alice"},
}
SIGNALEMENT = {
    "id": 17,
    "reporter": {"id": 3, "display_name": "Bob"},
    "item": {"id": 8, "titre": "Perceuse", "suspendue": False},
    "motif": "arnaque",
    "commentaire": "Annonce suspecte",
    "statut": "en_attente",
    "created_at": "2026-12-19T10:00:00",
    "traite_at": None,
}


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def _mock_item_detail(
    monkeypatch: pytest.MonkeyPatch,
    *,
    user_id: int | None = None,
    role: str = "member",
) -> None:
    monkeypatch.setattr(api_client, "get_item", lambda _item_id: ITEM)
    monkeypatch.setattr(
        api_client,
        "get_item_avis",
        lambda _item_id: {"moyenne": None, "nombre_avis": 0, "avis": []},
    )
    monkeypatch.setattr(
        api_client,
        "get_me",
        lambda _token: {"id": user_id, "role": role},
    )
    monkeypatch.setattr(api_client, "list_favoris", lambda **_kwargs: [])
    monkeypatch.setattr(
        api_client,
        "list_item_reservations",
        lambda _item_id, **_kwargs: [],
    )
    monkeypatch.setattr(
        api_client,
        "list_unread_message_counts",
        lambda _item_id, **_kwargs: [],
    )


def test_api_client_signalements_transmet_les_jetons_et_payloads() -> None:
    requests: list[httpx.Request] = []

    def handle_request(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.method == "GET":
            return httpx.Response(200, json=[SIGNALEMENT])
        return httpx.Response(200, json=SIGNALEMENT)

    client = ApiClient("http://backend")
    previous_http = client._http
    client._http = httpx.Client(
        base_url="http://backend",
        transport=httpx.MockTransport(handle_request),
    )
    previous_http.close()
    try:
        client.create_signalement(
            8,
            "arnaque",
            "Annonce suspecte",
            token="member-token",
        )
        client.list_signalements(
            token="admin-token",
            statut="en_attente",
            skip=10,
            limit=30,
        )
        client.traiter_signalement(
            17,
            decision="valide",
            suspendre_annonce=True,
            token="admin-token",
        )
    finally:
        client._http.close()

    assert [
        (request.method, request.url.path) for request in requests
    ] == [
        ("POST", "/items/8/signalements"),
        ("GET", "/signalements"),
        ("PATCH", "/signalements/17/traiter"),
    ]
    assert [
        request.headers["Authorization"] for request in requests
    ] == [
        "Bearer member-token",
        "Bearer admin-token",
        "Bearer admin-token",
    ]
    assert json.loads(requests[0].content) == {
        "motif": "arnaque",
        "commentaire": "Annonce suspecte",
    }
    assert dict(requests[1].url.params) == {
        "statut": "en_attente",
        "skip": "10",
        "limit": "30",
    }
    assert json.loads(requests[2].content) == {
        "decision": "valide",
        "suspendre_annonce": True,
    }


def test_fiche_annonce_affiche_le_formulaire_seulement_aux_non_proprietaires(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_item_detail(monkeypatch, user_id=3)
    member_page = client.get(
        "/items/8",
        cookies={"access_token": "member-token"},
    )
    assert member_page.status_code == 200
    assert 'action="/items/8/signaler"' in member_page.text
    assert 'name="motif"' in member_page.text
    assert 'name="commentaire"' in member_page.text

    _mock_item_detail(monkeypatch, user_id=2)
    owner_page = client.get(
        "/items/8",
        cookies={"access_token": "owner-token"},
    )
    assert owner_page.status_code == 200
    assert 'action="/items/8/signaler"' not in owner_page.text
    assert "Vous ne pouvez pas signaler votre propre annonce." in owner_page.text


def test_visiteur_est_invite_a_se_connecter_pour_signaler(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_item_detail(monkeypatch)

    response = client.get("/items/8")

    assert response.status_code == 200
    assert 'href="/connexion?suivant=/items/8"' in response.text
    assert 'action="/items/8/signaler"' not in response.text


def test_soumettre_signalement_redirige_apres_succes(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = []
    monkeypatch.setattr(
        api_client,
        "create_signalement",
        lambda item_id, motif, commentaire, token: calls.append(
            (item_id, motif, commentaire, token)
        ),
    )

    response = client.post(
        "/items/8/signaler",
        data={"motif": "comportement", "commentaire": "Comportement abusif"},
        cookies={"access_token": "member-token"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/items/8?signalement=ok"
    assert calls == [(8, "comportement", "Comportement abusif", "member-token")]


def test_echec_signalement_est_affiche_sans_message_de_succes(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_item_detail(monkeypatch, user_id=3)

    def reject_signalement(*_args, **_kwargs):
        raise ApiError(409, "Cette annonce a déjà été signalée.")

    monkeypatch.setattr(api_client, "create_signalement", reject_signalement)

    response = client.post(
        "/items/8/signaler",
        data={"motif": "arnaque", "commentaire": "Annonce suspecte"},
        cookies={"access_token": "member-token"},
    )

    assert response.status_code == 409
    assert "Cette annonce a déjà été signalée." in response.text
    assert "Signalement envoyé." not in response.text


def test_espace_admin_affiche_les_signalements_et_actions(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        api_client,
        "get_me",
        lambda _token: {"id": 1, "role": "admin"},
    )
    list_calls = []
    monkeypatch.setattr(
        api_client,
        "list_signalements",
        lambda **kwargs: list_calls.append(kwargs) or [SIGNALEMENT],
    )

    response = client.get(
        "/admin/signalements",
        cookies={"access_token": "admin-token"},
    )

    assert response.status_code == 200
    assert "Modération des signalements" in response.text
    assert "Perceuse" in response.text
    assert "Bob" in response.text
    assert "Annonce suspecte" in response.text
    assert 'name="decision" value="valide"' in response.text
    assert 'name="decision" value="rejete"' in response.text
    assert 'name="suspendre_annonce"' in response.text
    assert list_calls == [
        {"token": "admin-token", "skip": 0, "limit": 20}
    ]


def test_espace_admin_propose_la_pagination(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        api_client,
        "get_me",
        lambda _token: {"id": 1, "role": "admin"},
    )
    entries = [
        {**SIGNALEMENT, "id": signalement_id}
        for signalement_id in (17, 18)
    ]
    monkeypatch.setattr(
        api_client,
        "list_signalements",
        lambda **_kwargs: entries,
    )

    response = client.get(
        "/admin/signalements?skip=2&limit=2",
        cookies={"access_token": "admin-token"},
    )

    assert response.status_code == 200
    assert (
        'href="/admin/signalements?skip=0&amp;limit=2"' in response.text
    )
    assert (
        'href="/admin/signalements?skip=4&amp;limit=2"' in response.text
    )


def test_espace_admin_refuse_member_et_redirige_visiteur(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    list_signalements = []
    monkeypatch.setattr(
        api_client,
        "get_me",
        lambda _token: {"id": 2, "role": "member"},
    )
    monkeypatch.setattr(
        api_client,
        "list_signalements",
        lambda **kwargs: list_signalements.append(kwargs) or [SIGNALEMENT],
    )

    member_page = client.get(
        "/admin/signalements",
        cookies={"access_token": "member-token"},
    )
    member_action = client.post(
        "/admin/signalements/17/traiter",
        data={"decision": "valide"},
        cookies={"access_token": "member-token"},
    )
    visitor_page = client.get(
        "/admin/signalements",
        follow_redirects=False,
    )

    assert member_page.status_code == 403
    assert member_action.status_code == 403
    assert visitor_page.status_code == 303
    assert visitor_page.headers["location"] == (
        "/connexion?suivant=/admin/signalements"
    )
    assert list_signalements == []


def test_action_admin_transmet_decision_et_suspension(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        api_client,
        "get_me",
        lambda _token: {"id": 1, "role": "admin"},
    )
    calls = []
    monkeypatch.setattr(
        api_client,
        "traiter_signalement",
        lambda signalement_id, decision, suspendre_annonce, token: calls.append(
            (signalement_id, decision, suspendre_annonce, token)
        ),
    )

    response = client.post(
        "/admin/signalements/17/traiter",
        data={"decision": "valide", "suspendre_annonce": "true"},
        cookies={"access_token": "admin-token"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/admin/signalements?message=traite"
    assert calls == [(17, "valide", True, "admin-token")]


def test_lien_admin_signalements_visible_uniquement_aux_admins(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        api_client,
        "list_categories",
        lambda: [],
    )
    monkeypatch.setattr(
        api_client,
        "list_items",
        lambda **_kwargs: [],
    )

    monkeypatch.setattr(
        api_client,
        "get_me",
        lambda _token: {"id": 1, "role": "admin"},
    )
    admin_page = client.get(
        "/items",
        cookies={"access_token": "admin-token"},
    )

    monkeypatch.setattr(
        api_client,
        "get_me",
        lambda _token: {"id": 2, "role": "member"},
    )
    member_page = client.get(
        "/items",
        cookies={"access_token": "member-token"},
    )

    assert 'href="/admin/signalements"' in admin_page.text
    assert 'href="/admin/signalements"' not in member_page.text
