import unittest
from datetime import date
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from app.api_client import ApiClient, ApiError, api_client
from app.main import app


ITEM = {
    "id": 7,
    "titre": "Caméra",
    "description": "Caméra de test",
    "tarif_jour": "99.00",
    "disponible": True,
    "owner": {"id": 1, "display_name": "Alice"},
}
AVIS = {"moyenne": None, "nombre_avis": 0, "avis": []}
ESTIMATION = {
    "prix_total": "25.00",
    "detail_tarification": {
        "nb_jours": 3,
        "tarif_journalier_base": "12.00",
        "montant_avant_remise": "36.00",
        "regle_degressive": "aucune",
        "remise_pct": "0",
        "montant_remise": "0.00",
        "total_tarif_degressif": "36.00",
        "forfait_weekend_configure": "25.00",
        "forfait_weekend_retenu": True,
        "regle_appliquee": "forfait_weekend",
        "prix_total": "25.00",
    },
}


class TarifsDegressifsUITests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.client.close()

    def test_ui_creation_item_affiche_et_transmet_regles_tarifaires(self) -> None:
        token = "owner-token"
        form = self.client.get(
            "/items/new",
            cookies={"access_token": token},
        )
        self.assertEqual(form.status_code, 200)
        for field in ("remise_3j_pct", "remise_7j_pct", "forfait_weekend"):
            self.assertIn(f'name="{field}"', form.text)

        payload = {
            "titre": "Objet à tarif dégressif",
            "description": None,
            "tarif_jour": "10.00",
            "disponible": True,
            "categorie_id": None,
            "tags": [],
            "remise_3j_pct": "20",
            "remise_7j_pct": "35",
            "forfait_weekend": "25.00",
        }
        form_data = {
            "titre": payload["titre"],
            "tarif_jour": "10.00",
            "disponible": "on",
            "remise_3j_pct": "20",
            "remise_7j_pct": "35",
            "forfait_weekend": "25.00",
        }

        with patch.object(
            api_client,
            "create_item",
            side_effect=ApiError(422, "Règles tarifaires invalides"),
        ) as create_mock:
            invalid = self.client.post(
                "/items",
                data=form_data,
                cookies={"access_token": token},
            )

        self.assertEqual(invalid.status_code, 422)
        self.assertIn("Règles tarifaires invalides", invalid.text)
        self.assertIn('value="20"', invalid.text)
        self.assertIn('value="35"', invalid.text)
        self.assertIn('value="25.00"', invalid.text)
        create_mock.assert_called_once_with(payload, token=token)

        with patch.object(
            api_client,
            "create_item",
            return_value={"id": 12},
        ) as create_mock:
            created = self.client.post(
                "/items",
                data=form_data,
                cookies={"access_token": token},
                follow_redirects=False,
            )

        self.assertEqual(created.status_code, 303)
        self.assertEqual(created.headers["location"], "/items/12")
        create_mock.assert_called_once_with(payload, token=token)

    def test_ui_estimation_affiche_detail_avant_reservation(self) -> None:
        with (
            patch.object(api_client, "get_item", return_value=ITEM),
            patch.object(api_client, "get_item_avis", return_value=AVIS),
            patch.object(
                api_client,
                "estimate_item",
                return_value=ESTIMATION,
            ) as estimate_mock,
        ):
            response = self.client.get(
                "/items/7",
                params={
                    "date_debut": "2027-01-01",
                    "date_fin": "2027-01-04",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Estimation du prix", response.text)
        self.assertIn("Forfait week-end retenu : 25.00 €", response.text)
        self.assertIn("Total estimé : 25.00 €", response.text)
        self.assertIn('value="2027-01-01"', response.text)
        self.assertIn('value="2027-01-04"', response.text)
        estimate_mock.assert_called_once_with(
            7,
            date(2027, 1, 1),
            date(2027, 1, 4),
        )

        requests = []

        def respond(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            return httpx.Response(200, json=ESTIMATION)

        api = ApiClient("http://backend")
        api._http.close()
        api._http = httpx.Client(
            base_url="http://backend",
            transport=httpx.MockTransport(respond),
        )
        try:
            self.assertEqual(
                api.estimate_item(7, date(2027, 1, 1), date(2027, 1, 4)),
                ESTIMATION,
            )
        finally:
            api._http.close()

        self.assertEqual(requests[0].method, "GET")
        self.assertEqual(requests[0].url.path, "/items/7/estimation")
        self.assertEqual(
            dict(requests[0].url.params),
            {"date_debut": "2027-01-01", "date_fin": "2027-01-04"},
        )

    def test_ui_reservation_affiche_snapshot_et_historique_null(self) -> None:
        reservations = [
            {
                "id": 70,
                "item_id": 7,
                "borrower_id": 2,
                "date_debut": "2027-01-01",
                "date_fin": "2027-01-04",
                "statut": "terminee",
                "prix_total_fige": "25.00",
                "detail_tarification": ESTIMATION["detail_tarification"],
            },
            {
                "id": 71,
                "item_id": 7,
                "borrower_id": 3,
                "date_debut": "2026-12-01",
                "date_fin": "2026-12-03",
                "statut": "terminee",
                "prix_total_fige": None,
                "detail_tarification": None,
            },
        ]
        with (
            patch.object(api_client, "get_item", return_value=ITEM),
            patch.object(api_client, "get_item_avis", return_value=AVIS),
            patch.object(api_client, "get_me", return_value={"id": 1}),
            patch.object(
                api_client,
                "list_item_reservations",
                return_value=reservations,
            ),
            patch.object(
                api_client,
                "list_unread_message_counts",
                return_value=[],
            ),
            patch.object(
                api_client,
                "get_etats_des_lieux",
                return_value={"depart": None, "retour": None},
            ),
            patch.object(api_client, "list_prolongations", return_value=[]),
        ):
            response = self.client.get(
                "/items/7",
                cookies={"access_token": "owner-token"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn("25.00 €", response.text)
        self.assertIn("Forfait week-end appliqué.", response.text)
        self.assertIn("Tarif figé indisponible (réservation antérieure).", response.text)
        self.assertNotIn("99.00 € × 2", response.text)


if __name__ == "__main__":
    unittest.main()
