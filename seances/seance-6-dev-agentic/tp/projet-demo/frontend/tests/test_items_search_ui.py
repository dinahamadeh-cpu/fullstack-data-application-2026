import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from app.api_client import ApiClient, ApiError, api_client
from app.main import app


CATEGORIES = [{"id": 2, "nom": "Audiovisuel"}]
ITEM = {
    "id": 7,
    "titre": "Caméra",
    "tarif_jour": "25.00",
    "disponible": True,
}


class ItemsSearchUiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.client.close()

    def test_api_client_transmet_filtres_et_charge_categories(self) -> None:
        requests: list[httpx.Request] = []

        def handle_request(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            if request.url.path == "/categories":
                return httpx.Response(200, json=CATEGORIES)
            return httpx.Response(200, json=[])

        client = ApiClient("http://backend")
        previous_http = client._http
        client._http = httpx.Client(
            base_url="http://backend",
            transport=httpx.MockTransport(handle_request),
        )
        previous_http.close()
        try:
            client.list_categories()
            client.list_items(
                q="caméra",
                categorie_id="2",
                prix_min="10",
                prix_max="30",
                date_debut="2027-01-10",
                date_fin="2027-01-15",
                tri="prix_croissant",
            )
        finally:
            client._http.close()

        self.assertEqual(
            [request.url.path for request in requests],
            ["/categories", "/items"],
        )
        self.assertEqual(
            dict(requests[1].url.params),
            {
                "q": "caméra",
                "categorie_id": "2",
                "prix_min": "10",
                "prix_max": "30",
                "date_debut": "2027-01-10",
                "date_fin": "2027-01-15",
                "tri": "prix_croissant",
            },
        )

    def test_ac_01_1_formulaire_transmet_filtres_et_tri(self) -> None:
        filters = {
            "q": "caméra",
            "categorie_id": "2",
            "prix_min": "10",
            "prix_max": "30",
            "date_debut": "2027-01-10",
            "date_fin": "2027-01-15",
            "tri": "prix_croissant",
        }
        with (
            patch.object(api_client, "list_categories", return_value=CATEGORIES),
            patch.object(api_client, "list_items", return_value=[ITEM]) as list_items,
        ):
            response = self.client.get("/items", params=filters)

        self.assertEqual(response.status_code, 200)
        list_items.assert_called_once_with(**filters)
        self.assertIn('value="caméra"', response.text)
        self.assertIn('<option value="2" selected>', response.text)
        self.assertIn('<option value="prix_croissant" selected>', response.text)
        self.assertIn("Caméra", response.text)

    def test_ac_01_4_affiche_erreur_de_validation(self) -> None:
        error = ApiError(
            422,
            [{"loc": ["query", "prix_min"], "msg": "Input should be greater than or equal to 0"}],
        )
        with (
            patch.object(api_client, "list_categories", return_value=CATEGORIES),
            patch.object(api_client, "list_items", side_effect=error),
        ):
            response = self.client.get("/items", params={"prix_min": "-1"})

        self.assertEqual(response.status_code, 422)
        self.assertIn('role="alert"', response.text)
        self.assertIn("prix_min", response.text)
        self.assertIn('value="-1"', response.text)
        self.assertNotIn("Aucun objet ne correspond à ces critères.", response.text)

    def test_ac_01_6_affiche_etat_sans_resultat(self) -> None:
        with (
            patch.object(api_client, "list_categories", return_value=CATEGORIES),
            patch.object(api_client, "list_items", return_value=[]),
        ):
            response = self.client.get(
                "/items",
                params={"q": "objet-introuvable"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Aucun objet ne correspond à ces critères.", response.text)
        self.assertNotIn("Aucun matériel n'est disponible", response.text)

