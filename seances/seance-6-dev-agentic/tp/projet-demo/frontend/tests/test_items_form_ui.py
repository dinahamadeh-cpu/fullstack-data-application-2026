import json
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from app.api_client import ApiClient, ApiError, api_client
from app.main import app


CATEGORIES = [
    {"id": 2, "nom": "Audiovisuel"},
    {"id": 3, "nom": "Camping"},
]
ITEM = {
    "id": 7,
    "titre": "Caméra",
    "description": "Caméra de test",
    "tarif_jour": "25.00",
    "disponible": True,
    "categorie": CATEGORIES[0],
    "tags": [{"id": 1, "nom": "batterie"}, {"id": 2, "nom": "compacte"}],
    "owner": {"id": 9, "display_name": "Alice"},
}
AVIS = {"moyenne": None, "nombre_avis": 0, "avis": []}


class ItemsFormUiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.client.close()

    def test_api_client_modification_annonce_transmet_patch_et_jeton(self) -> None:
        requests: list[httpx.Request] = []

        def handle_request(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            return httpx.Response(200, json=ITEM)

        client = ApiClient("http://backend")
        previous_http = client._http
        client._http = httpx.Client(
            base_url="http://backend",
            transport=httpx.MockTransport(handle_request),
        )
        previous_http.close()
        try:
            client.update_item(
                7,
                {"titre": "Caméra modifiée", "tags": ["batterie"]},
                token="owner-token",
            )
        finally:
            client._http.close()

        self.assertEqual(requests[0].method, "PATCH")
        self.assertEqual(requests[0].url.path, "/items/7")
        self.assertEqual(requests[0].headers["Authorization"], "Bearer owner-token")
        self.assertEqual(
            json.loads(requests[0].content),
            {"titre": "Caméra modifiée", "tags": ["batterie"]},
        )

    def test_ac_03_1_formulaire_creation_transmet_categorie_et_tags(self) -> None:
        with (
            patch.object(api_client, "list_categories", return_value=CATEGORIES),
            patch.object(api_client, "create_item", return_value=ITEM) as create_item,
        ):
            response = self.client.post(
                "/items",
                data={
                    "titre": "Caméra",
                    "description": "Pour filmer",
                    "tarif_jour": "25.00",
                    "categorie_id": "2",
                    "tags": " Batterie, compacte ,, ",
                    "disponible": "true",
                },
                cookies={"access_token": "owner-token"},
                follow_redirects=False,
            )

        self.assertEqual(response.status_code, 303)
        create_item.assert_called_once_with(
            {
                "titre": "Caméra",
                "description": "Pour filmer",
                "tarif_jour": "25.00",
                "disponible": True,
                "categorie_id": 2,
                "tags": ["Batterie", "compacte"],
                "remise_3j_pct": None,
                "remise_7j_pct": None,
                "forfait_weekend": None,
            },
            token="owner-token",
        )

    def test_formulaire_modification_pre_rempli_et_reserve_au_proprietaire(self) -> None:
        with (
            patch.object(api_client, "get_item", return_value=ITEM),
            patch.object(
                api_client,
                "get_me",
                return_value={"id": 9, "role": "member"},
            ),
            patch.object(api_client, "list_categories", return_value=CATEGORIES),
        ):
            response = self.client.get(
                "/items/7/modifier",
                cookies={"access_token": "owner-token"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn('action="/items/7/modifier"', response.text)
        self.assertIn('value="Caméra"', response.text)
        self.assertIn('value="batterie, compacte"', response.text)
        self.assertIn('<option value="2" selected>', response.text)

    def test_modification_annonce_transmet_categorie_et_tags(self) -> None:
        with patch.object(api_client, "update_item", return_value=ITEM) as update_item:
            response = self.client.post(
                "/items/7/modifier",
                data={
                    "titre": "Caméra modifiée",
                    "description": "Description modifiée",
                    "tarif_jour": "30.00",
                    "categorie_id": "3",
                    "tags": "extérieur, grand angle",
                    "disponible": "true",
                },
                cookies={"access_token": "owner-token"},
                follow_redirects=False,
            )

        self.assertEqual(response.status_code, 303)
        update_item.assert_called_once_with(
            7,
            {
                "titre": "Caméra modifiée",
                "description": "Description modifiée",
                "tarif_jour": "30.00",
                "disponible": True,
                "categorie_id": 3,
                "tags": ["extérieur", "grand angle"],
            },
            token="owner-token",
        )

    def test_ac_03_3_refus_modification_tiers_visible(self) -> None:
        with (
            patch.object(api_client, "get_item", return_value=ITEM),
            patch.object(
                api_client,
                "get_me",
                return_value={"id": 10, "role": "member"},
            ),
            patch.object(api_client, "list_categories") as list_categories,
        ):
            response = self.client.get(
                "/items/7/modifier",
                cookies={"access_token": "other-user-token"},
            )

        self.assertEqual(response.status_code, 403)
        self.assertIn("Seul le propriétaire", response.text)
        self.assertNotIn('action="/items/7/modifier"', response.text)
        list_categories.assert_not_called()

        with patch.object(
            api_client,
            "update_item",
            side_effect=ApiError(403, "Vous n'êtes pas le propriétaire de cet objet."),
        ) as update_item, patch.object(
            api_client,
            "get_me",
            return_value={"id": 10, "role": "member"},
        ):
            post_response = self.client.post(
                "/items/7/modifier",
                data={
                    "titre": "Tentative",
                    "tarif_jour": "25.00",
                    "categorie_id": "",
                    "tags": "",
                },
                cookies={"access_token": "other-user-token"},
            )

        self.assertEqual(post_response.status_code, 403)
        self.assertIn("propriétaire de cet objet", post_response.text)
        update_item.assert_called_once()

    def test_ac_03_4_erreur_validation_preserve_saisie_modification(self) -> None:
        with (
            patch.object(api_client, "update_item", side_effect=ApiError(422, "Tags invalides.")),
            patch.object(api_client, "get_item", return_value=ITEM),
            patch.object(api_client, "list_categories", return_value=CATEGORIES),
            patch.object(
                api_client,
                "get_me",
                return_value={"id": 9, "role": "member"},
            ),
        ):
            response = self.client.post(
                "/items/7/modifier",
                data={
                    "titre": "Nouveau titre",
                    "description": "Nouvelle description",
                    "tarif_jour": "30.00",
                    "categorie_id": "3",
                    "tags": "un, deux, trois",
                    "disponible": "true",
                },
                cookies={"access_token": "owner-token"},
            )

        self.assertEqual(response.status_code, 422)
        self.assertIn("Tags invalides.", response.text)
        self.assertIn('value="Nouveau titre"', response.text)
        self.assertIn('value="un, deux, trois"', response.text)
        self.assertIn('<option value="3" selected>', response.text)

    def test_fiche_objet_affiche_categorie_tags_et_lien_proprietaire(self) -> None:
        with (
            patch.object(api_client, "get_item", return_value=ITEM),
            patch.object(api_client, "get_item_avis", return_value=AVIS),
            patch.object(
                api_client,
                "get_me",
                return_value={"id": 9, "role": "member"},
            ),
            patch.object(api_client, "list_item_reservations", return_value=[]),
            patch.object(api_client, "list_unread_message_counts", return_value=[]),
        ):
            response = self.client.get(
                "/items/7",
                cookies={"access_token": "owner-token"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Audiovisuel", response.text)
        self.assertIn("batterie", response.text)
        self.assertIn("compacte", response.text)
        self.assertIn('href="/items/7/modifier"', response.text)
