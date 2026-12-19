import json
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from app.api_client import ApiClient, ApiError, api_client
from app.main import app


CATEGORIES = [
    {"id": 1, "nom": "Bricolage"},
    {"id": 2, "nom": "Audiovisuel"},
    {"id": 3, "nom": "Camping"},
    {"id": 4, "nom": "Électronique"},
]


class CategoriesUiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.client.close()

    def test_api_client_categories_transmet_actions_et_jeton(self) -> None:
        requests: list[httpx.Request] = []

        def handle_request(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            if request.method == "DELETE":
                return httpx.Response(204)
            return httpx.Response(200, json={"id": 2, "nom": "Audiovisuel"})

        client = ApiClient("http://backend")
        previous_http = client._http
        client._http = httpx.Client(
            base_url="http://backend",
            transport=httpx.MockTransport(handle_request),
        )
        previous_http.close()
        try:
            client.create_category({"nom": "Audiovisuel"}, token="admin-token")
            client.update_category(
                2,
                {"nom": "Vidéo"},
                token="admin-token",
            )
            client.delete_category(2, token="admin-token")
        finally:
            client._http.close()

        self.assertEqual(
            [(request.method, request.url.path) for request in requests],
            [
                ("POST", "/categories"),
                ("PATCH", "/categories/2"),
                ("DELETE", "/categories/2"),
            ],
        )
        self.assertEqual(
            [request.headers["Authorization"] for request in requests],
            ["Bearer admin-token"] * 3,
        )
        self.assertEqual(json.loads(requests[0].content), {"nom": "Audiovisuel"})
        self.assertEqual(json.loads(requests[1].content), {"nom": "Vidéo"})

    def test_ac_02_1_admin_visualise_et_gere_categories(self) -> None:
        with (
            patch.object(
                api_client,
                "get_me",
                return_value={"id": 1, "role": "admin"},
            ),
            patch.object(api_client, "list_categories", return_value=CATEGORIES),
        ):
            response = self.client.get(
                "/admin/categories",
                cookies={"access_token": "admin-token"},
            )

        self.assertEqual(response.status_code, 200)
        for category in CATEGORIES:
            self.assertIn(category["nom"], response.text)
        self.assertIn("Gérer les catégories", response.text)
        self.assertIn('action="/admin/categories"', response.text)

    def test_ac_02_1_admin_cree_renomme_et_supprime_categorie(self) -> None:
        with (
            patch.object(
                api_client,
                "get_me",
                return_value={"id": 1, "role": "admin"},
            ),
            patch.object(api_client, "create_category") as create_category,
            patch.object(api_client, "update_category") as update_category,
            patch.object(api_client, "delete_category") as delete_category,
        ):
            created = self.client.post(
                "/admin/categories",
                data={"nom": "Électronique"},
                cookies={"access_token": "admin-token"},
                follow_redirects=False,
            )
            updated = self.client.post(
                "/admin/categories/4/modifier",
                data={"nom": "Son et image"},
                cookies={"access_token": "admin-token"},
                follow_redirects=False,
            )
            deleted = self.client.post(
                "/admin/categories/4/supprimer",
                cookies={"access_token": "admin-token"},
                follow_redirects=False,
            )

        self.assertEqual(
            [created.status_code, updated.status_code, deleted.status_code],
            [303, 303, 303],
        )
        self.assertEqual(
            [created.headers["location"], updated.headers["location"], deleted.headers["location"]],
            [
                "/admin/categories?message=created",
                "/admin/categories?message=updated",
                "/admin/categories?message=deleted",
            ],
        )
        create_category.assert_called_once_with(
            {"nom": "Électronique"},
            token="admin-token",
        )
        update_category.assert_called_once_with(
            4,
            {"nom": "Son et image"},
            token="admin-token",
        )
        delete_category.assert_called_once_with(4, token="admin-token")

    def test_ac_02_2_membre_ne_peut_pas_gerer_les_categories(self) -> None:
        with (
            patch.object(
                api_client,
                "get_me",
                return_value={"id": 2, "role": "member"},
            ),
            patch.object(api_client, "list_categories") as list_categories,
            patch.object(api_client, "create_category") as create_category,
        ):
            page = self.client.get(
                "/admin/categories",
                cookies={"access_token": "member-token"},
            )
            submission = self.client.post(
                "/admin/categories",
                data={"nom": "Interdite"},
                cookies={"access_token": "member-token"},
            )

        self.assertEqual(page.status_code, 403)
        self.assertEqual(submission.status_code, 403)
        self.assertNotIn("Gérer les catégories", page.text)
        self.assertNotIn("Gérer les catégories", submission.text)
        list_categories.assert_not_called()
        create_category.assert_not_called()

    def test_ac_02_2_lien_admin_visible_uniquement_selon_profil(self) -> None:
        with (
            patch.object(
                api_client,
                "get_me",
                return_value={"id": 1, "role": "admin"},
            ),
            patch.object(api_client, "list_categories", return_value=CATEGORIES),
            patch.object(api_client, "list_items", return_value=[]),
        ):
            admin_page = self.client.get(
                "/items",
                cookies={"access_token": "admin-token"},
            )

        with (
            patch.object(
                api_client,
                "get_me",
                return_value={"id": 2, "role": "member"},
            ),
            patch.object(api_client, "list_categories", return_value=CATEGORIES),
            patch.object(api_client, "list_items", return_value=[]),
        ):
            member_page = self.client.get(
                "/items",
                cookies={"access_token": "member-token"},
            )

        self.assertIn('href="/admin/categories"', admin_page.text)
        self.assertNotIn('href="/admin/categories"', member_page.text)

    def test_creation_categorie_preserve_nom_apres_erreur_validation(self) -> None:
        with (
            patch.object(
                api_client,
                "get_me",
                return_value={"id": 1, "role": "admin"},
            ),
            patch.object(
                api_client,
                "create_category",
                side_effect=ApiError(409, "Cette catégorie existe déjà."),
            ),
            patch.object(api_client, "list_categories", return_value=CATEGORIES),
        ):
            response = self.client.post(
                "/admin/categories",
                data={"nom": "Audiovisuel"},
                cookies={"access_token": "admin-token"},
            )

        self.assertEqual(response.status_code, 409)
        self.assertIn("Cette catégorie existe déjà.", response.text)
        self.assertIn('value="Audiovisuel"', response.text)

    def test_administration_categorie_necessite_authentification(self) -> None:
        response = self.client.get(
            "/admin/categories",
            follow_redirects=False,
        )

        self.assertEqual(response.status_code, 303)
        self.assertEqual(
            response.headers["location"],
            "/connexion?suivant=/admin/categories",
        )
