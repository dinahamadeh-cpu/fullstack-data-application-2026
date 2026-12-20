import httpx
import pytest
from fastapi.testclient import TestClient

from app.api_client import ApiClient, ApiError, api_client
from app.main import app


TABLEAU_DE_BORD = {
    "objets_pretes": [
        {"id": 8, "titre": "Perceuse", "taux_occupation": "20.0"}
    ],
    "emprunts_actifs": [
        {
            "id": 12,
            "item_id": 9,
            "item_titre": "Appareil photo",
            "date_debut": "2026-12-10",
            "date_fin": "2026-12-12",
            "prix_total_fige": "25.00",
            "statut": "litige",
        }
    ],
    "emprunts_passes": [
        {
            "id": 13,
            "item_id": 10,
            "item_titre": "Trépied",
            "date_debut": "2026-11-10",
            "date_fin": "2026-11-12",
            "prix_total_fige": "12.00",
            "statut": "terminee",
        }
    ],
    "emprunts_annules": [],
    "bilan": {
        "revenus": "50.00",
        "depenses": "12.00",
        "incomplet": False,
    },
}


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_api_client_compte_transmet_jeton_et_preserve_csv() -> None:
    requests = []

    def handle_request(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/compte/tableau-de-bord":
            return httpx.Response(200, json=TABLEAU_DE_BORD)
        return httpx.Response(
            200,
            content=b"reservation_id,role\r\n1,emprunteur\r\n",
            headers={
                "Content-Type": "text/csv; charset=utf-8",
                "Content-Disposition": (
                    'attachment; filename="historique-reservations.csv"'
                ),
                "Cache-Control": "no-store",
            },
        )

    client = ApiClient("http://backend")
    previous_http = client._http
    client._http = httpx.Client(
        base_url="http://backend",
        transport=httpx.MockTransport(handle_request),
    )
    previous_http.close()
    try:
        assert client.get_personal_dashboard("member-token") == TABLEAU_DE_BORD
        content, headers = client.download_personal_history("member-token")
    finally:
        client._http.close()

    assert [request.url.path for request in requests] == [
        "/compte/tableau-de-bord",
        "/compte/historique.csv",
    ]
    assert all(
        request.headers["Authorization"] == "Bearer member-token"
        for request in requests
    )
    assert content == b"reservation_id,role\r\n1,emprunteur\r\n"
    assert headers["content-type"] == "text/csv; charset=utf-8"
    assert (
        headers["content-disposition"]
        == 'attachment; filename="historique-reservations.csv"'
    )
    assert headers["cache-control"] == "no-store"


def test_ac_01_2_visiteur_redirige_vers_connexion(
    client: TestClient,
) -> None:
    response = client.get("/mon-compte", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/connexion?suivant=/mon-compte"


def test_ac_01_1_page_mon_compte_affiche_trois_vues(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(api_client, "get_me", lambda _token: {"role": "member"})
    monkeypatch.setattr(
        api_client,
        "get_personal_dashboard",
        lambda _token: TABLEAU_DE_BORD,
    )

    response = client.get(
        "/mon-compte",
        cookies={"access_token": "member-token"},
    )

    assert response.status_code == 200
    assert "Mes objets prêtés" in response.text
    assert "Mes emprunts" in response.text
    assert "Revenus / dépenses" in response.text
    assert "Perceuse" in response.text
    assert "20.0 %" in response.text
    assert "En litige" in response.text
    assert "50.00 €" in response.text
    assert 'href="/mon-compte/historique.csv"' in response.text
    assert 'href="/mon-compte"' in response.text


def test_ac_01_4_page_vide_affiche_etats_vides_et_zero(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    empty_dashboard = {
        "objets_pretes": [],
        "emprunts_actifs": [],
        "emprunts_passes": [],
        "emprunts_annules": [],
        "bilan": {
            "revenus": "0.00",
            "depenses": "0.00",
            "incomplet": False,
        },
    }
    monkeypatch.setattr(api_client, "get_me", lambda _token: {"role": "member"})
    monkeypatch.setattr(
        api_client,
        "get_personal_dashboard",
        lambda _token: empty_dashboard,
    )

    response = client.get(
        "/mon-compte",
        cookies={"access_token": "member-token"},
    )

    assert response.status_code == 200
    assert "Vous n'avez pas encore d'objet prêté." in response.text
    assert "Aucun emprunt dans la catégorie" in response.text
    assert "0.00 €" in response.text


def test_ac_04_4_page_signale_bilan_incomplet(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    incomplete_dashboard = {
        **TABLEAU_DE_BORD,
        "bilan": {**TABLEAU_DE_BORD["bilan"], "incomplet": True},
    }
    monkeypatch.setattr(api_client, "get_me", lambda _token: {"role": "member"})
    monkeypatch.setattr(
        api_client,
        "get_personal_dashboard",
        lambda _token: incomplete_dashboard,
    )

    response = client.get(
        "/mon-compte",
        cookies={"access_token": "member-token"},
    )

    assert response.status_code == 200
    assert "le bilan est incomplet" in response.text


def test_ac_05_4_action_csv_transmet_jeton_et_retourne_fichier(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    content = b"reservation_id,role\r\n1,emprunteur\r\n"
    headers = {
        "content-type": "text/csv; charset=utf-8",
        "content-disposition": (
            'attachment; filename="historique-reservations.csv"'
        ),
        "cache-control": "no-store",
    }
    calls = []

    def download(token: str):
        calls.append(token)
        return content, headers

    monkeypatch.setattr(api_client, "download_personal_history", download)

    response = client.get(
        "/mon-compte/historique.csv",
        cookies={"access_token": "member-token"},
    )

    assert response.status_code == 200
    assert response.content == content
    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    assert (
        response.headers["content-disposition"]
        == 'attachment; filename="historique-reservations.csv"'
    )
    assert response.headers["cache-control"] == "no-store"
    assert calls == ["member-token"]


def test_page_mon_compte_redirige_une_session_expiree(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def reject_expired_token(_token: str):
        raise ApiError(401, "Jeton invalide")

    monkeypatch.setattr(
        api_client,
        "get_personal_dashboard",
        reject_expired_token,
    )

    response = client.get(
        "/mon-compte",
        cookies={"access_token": "expired-token"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/connexion?suivant=/mon-compte"
    assert "access_token" in response.headers["set-cookie"]
