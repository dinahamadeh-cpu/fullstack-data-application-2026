import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api_client import ApiClient, ApiError, api_client
from app.main import app
from app.routers import items as items_router
from app.routers import reservations as reservations_router

ITEM_ID = 11
RESERVATION_ID = 22
OWNER_ID = 33
BORROWER_ID = 44

ITEM = {
    "id": ITEM_ID,
    "titre": "Appareil photo",
    "description": "Pour un tournage",
    "tarif_jour": "12.00",
    "disponible": True,
    "owner": {"id": OWNER_ID, "display_name": "Prêteur"},
}
RESERVATION = {
    "id": RESERVATION_ID,
    "item_id": ITEM_ID,
    "borrower_id": BORROWER_ID,
    "date_debut": "2026-12-17",
    "date_fin": "2026-12-19",
    "statut": "active",
}
MESSAGES = [
    {
        "id": 1,
        "reservation_id": RESERVATION_ID,
        "auteur_id": OWNER_ID,
        "contenu": "<script>alerte</script>",
        "created_at": "2026-12-19T10:00:00+00:00",
        "lu_at": None,
    },
    {
        "id": 2,
        "reservation_id": RESERVATION_ID,
        "auteur_id": BORROWER_ID,
        "contenu": "Merci !",
        "created_at": "2026-12-19T10:05:00+00:00",
        "lu_at": None,
    },
]


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def _configure_item_detail(
    monkeypatch: pytest.MonkeyPatch,
    *,
    user_id: int,
    role: str = "member",
    reservations: list[dict] | None = None,
    unread_counts: list[dict] | None = None,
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
        lambda _item_id, **_kwargs: reservations or [],
    )
    monkeypatch.setattr(
        api_client,
        "list_unread_message_counts",
        lambda _item_id, **_kwargs: unread_counts or [],
    )
    monkeypatch.setattr(
        api_client,
        "get_etats_des_lieux",
        lambda _reservation_id, **_kwargs: {},
    )
    monkeypatch.setattr(
        api_client,
        "list_prolongations",
        lambda _reservation_id, **_kwargs: [],
    )
    monkeypatch.setattr(
        api_client,
        "get_passation",
        lambda _reservation_id, **_kwargs: {
            "tentatives_retrait": 0,
            "tentatives_restitution": 0,
            "retrait_valide_at": None,
            "restitution_valide_at": None,
        },
    )


def _configure_thread_api(
    monkeypatch: pytest.MonkeyPatch,
    *,
    user_id: int = BORROWER_ID,
    reservation: dict = RESERVATION,
    messages: list[dict] = MESSAGES,
) -> None:
    monkeypatch.setattr(
        api_client,
        "get_me",
        lambda _token: {"id": user_id, "role": "member"},
    )
    monkeypatch.setattr(
        api_client,
        "list_reservation_messages",
        lambda _reservation_id, _token: messages,
    )
    monkeypatch.setattr(
        api_client,
        "get_reservation",
        lambda _reservation_id, _token: reservation,
    )


def test_api_client_messaging_methods_transmit_token_and_payload() -> None:
    requests = []

    def handle_request(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.method == "POST":
            return httpx.Response(201, json=MESSAGES[0])
        if request.url.path.endswith("/messages"):
            return httpx.Response(200, json=MESSAGES)
        if request.url.path.endswith("/non-lus"):
            return httpx.Response(
                200,
                json=[{"reservation_id": RESERVATION_ID, "nombre_non_lus": 2}],
            )
        return httpx.Response(200, json=RESERVATION)

    client = ApiClient("http://backend")
    previous_http = client._http
    client._http = httpx.Client(
        base_url="http://backend",
        transport=httpx.MockTransport(handle_request),
    )
    previous_http.close()
    try:
        client.list_unread_message_counts(ITEM_ID, token="member-token")
        client.list_reservation_messages(RESERVATION_ID, token="member-token")
        client.get_reservation(RESERVATION_ID, token="member-token")
        client.create_reservation_message(
            RESERVATION_ID,
            "Bonjour",
            token="member-token",
        )
    finally:
        client._http.close()

    assert [(request.method, request.url.path) for request in requests] == [
        ("GET", "/reservations/messages/non-lus"),
        ("GET", f"/reservations/{RESERVATION_ID}/messages"),
        ("GET", f"/reservations/{RESERVATION_ID}"),
        ("POST", f"/reservations/{RESERVATION_ID}/messages"),
    ]
    assert requests[0].url.params["item_id"] == str(ITEM_ID)
    assert json.loads(requests[3].read()) == {"contenu": "Bonjour"}
    assert all(
        request.headers["Authorization"] == "Bearer member-token"
        for request in requests
    )


@pytest.mark.parametrize(
    ("user_id", "role", "expected_links"),
    [
        (OWNER_ID, "member", 1),
        (BORROWER_ID, "member", 1),
        (55, "member", 0),
        (66, "admin", 1),
    ],
)
def test_item_detail_shows_conversation_only_to_authorized_users(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    user_id: int,
    role: str,
    expected_links: int,
) -> None:
    _configure_item_detail(
        monkeypatch,
        user_id=user_id,
        role=role,
        reservations=[RESERVATION],
        unread_counts=[
            {"reservation_id": RESERVATION_ID, "nombre_non_lus": 2}
        ],
    )

    response = client.get(
        f"/items/{ITEM_ID}",
        cookies={"access_token": "member-token"},
    )

    assert response.status_code == 200
    assert response.text.count(
        f'href="/reservations/{RESERVATION_ID}/messages"'
    ) == expected_links
    if user_id in (OWNER_ID, BORROWER_ID):
        assert "2 messages non lus" in response.text
    else:
        assert "2 messages non lus" not in response.text


def test_item_detail_badges_are_per_reservation(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    other_reservation = {
        **RESERVATION,
        "id": RESERVATION_ID + 1,
        "date_debut": "2027-01-01",
        "date_fin": "2027-01-03",
    }
    _configure_item_detail(
        monkeypatch,
        user_id=OWNER_ID,
        reservations=[RESERVATION, other_reservation],
        unread_counts=[
            {"reservation_id": RESERVATION_ID, "nombre_non_lus": 1}
        ],
    )

    response = client.get(
        f"/items/{ITEM_ID}",
        cookies={"access_token": "owner-token"},
    )

    assert response.status_code == 200
    assert response.text.count("1 message non lu") == 1
    assert response.text.count('>Conversation</a>') == 2


def test_thread_page_displays_escaped_messages_and_send_form(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure_thread_api(monkeypatch)

    response = client.get(
        f"/reservations/{RESERVATION_ID}/messages",
        cookies={"access_token": "borrower-token"},
    )

    assert response.status_code == 200
    assert "Aucun message pour le moment." not in response.text
    assert "&lt;script&gt;alerte&lt;/script&gt;" in response.text
    assert "<script>alerte</script>" not in response.text
    assert response.text.index(
        "&lt;script&gt;alerte"
    ) < response.text.index("Merci !")
    assert f'action="/reservations/{RESERVATION_ID}/messages"' in response.text
    assert 'maxlength="1000"' in response.text


def test_cancelled_thread_is_read_only(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure_thread_api(
        monkeypatch,
        reservation={**RESERVATION, "statut": "annulee"},
    )

    response = client.get(
        f"/reservations/{RESERVATION_ID}/messages",
        cookies={"access_token": "borrower-token"},
    )

    assert response.status_code == 200
    assert "lecture seule" in response.text
    assert f'action="/reservations/{RESERVATION_ID}/messages"' not in response.text


def test_send_message_redirects_to_thread(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent = []
    monkeypatch.setattr(
        reservations_router.api_client,
        "create_reservation_message",
        lambda reservation_id, contenu, **_kwargs: sent.append(
            (reservation_id, contenu)
        ),
    )

    response = client.post(
        f"/reservations/{RESERVATION_ID}/messages",
        data={"contenu": "Bonjour"},
        cookies={"access_token": "borrower-token"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == (
        f"/reservations/{RESERVATION_ID}/messages"
    )
    assert sent == [(RESERVATION_ID, "Bonjour")]


def test_invalid_message_keeps_form_input_and_error(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure_thread_api(monkeypatch)

    def reject_message(_reservation_id: int, _contenu: str, **_kwargs):
        raise ApiError(422, "Le message est invalide")

    monkeypatch.setattr(
        reservations_router.api_client,
        "create_reservation_message",
        reject_message,
    )

    response = client.post(
        f"/reservations/{RESERVATION_ID}/messages",
        data={"contenu": " À corriger "},
        cookies={"access_token": "borrower-token"},
    )

    assert response.status_code == 422
    assert "Le message est invalide" in response.text
    assert "À corriger" in response.text


def test_thread_page_redirects_anonymous_user_to_login(
    client: TestClient,
) -> None:
    response = client.get(
        f"/reservations/{RESERVATION_ID}/messages",
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == (
        f"/connexion?suivant=/reservations/{RESERVATION_ID}/messages"
    )


@pytest.mark.parametrize("status_code", [403, 404])
def test_thread_page_displays_forbidden_or_missing_reservation(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    status_code: int,
) -> None:
    monkeypatch.setattr(
        api_client,
        "get_me",
        lambda _token: {"id": BORROWER_ID, "role": "member"},
    )

    def reject_thread(_reservation_id: int, _token: str):
        raise ApiError(status_code, "Accès refusé")

    monkeypatch.setattr(
        api_client,
        "list_reservation_messages",
        reject_thread,
    )

    response = client.get(
        f"/reservations/{RESERVATION_ID}/messages",
        cookies={"access_token": "member-token"},
    )

    assert response.status_code == status_code
    assert "Messagerie indisponible" in response.text
