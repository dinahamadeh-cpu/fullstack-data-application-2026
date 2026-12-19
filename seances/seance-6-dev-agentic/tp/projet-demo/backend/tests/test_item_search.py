import pytest
from fastapi.testclient import TestClient


def _create_category(client_admin: TestClient, name: str) -> int:
    response = client_admin.post("/categories", json={"nom": name})
    assert response.status_code == 201
    return response.json()["id"]


def _create_item(
    client_alice: TestClient,
    title: str,
    price: float,
    *,
    category_id: int | None = None,
    description: str | None = None,
    tags: list[str] | None = None,
) -> int:
    response = client_alice.post(
        "/items",
        json={
            "titre": title,
            "description": description,
            "tarif_jour": price,
            "categorie_id": category_id,
            "tags": tags or [],
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_ac_01_1_combine_filtres_et_tri(
    client: TestClient,
    client_alice: TestClient,
    client_admin: TestClient,
) -> None:
    category_id = _create_category(client_admin, "Bricolage")
    other_category_id = _create_category(client_admin, "Camping")

    expensive_id = _create_item(
        client_alice,
        "Perceuse chère",
        20.0,
        category_id=category_id,
        tags=["batterie"],
    )
    cheap_matching_id = _create_item(
        client_alice,
        "Perceuse abordable",
        10.0,
        category_id=category_id,
        tags=["Batterie"],
    )
    too_cheap_id = _create_item(
        client_alice,
        "Perceuse sous budget",
        5.0,
        category_id=category_id,
        tags=["batterie"],
    )
    wrong_category_id = _create_item(
        client_alice,
        "Matériel de camping",
        15.0,
        category_id=other_category_id,
        tags=["batterie"],
    )

    response = client.get(
        "/items",
        params={
            "q": "batterie",
            "categorie_id": category_id,
            "prix_min": 10,
            "prix_max": 20,
            "date_debut": "2027-01-10",
            "date_fin": "2027-01-15",
            "tri": "prix_croissant",
        },
    )

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [
        cheap_matching_id,
        expensive_id,
    ]
    assert too_cheap_id not in [item["id"] for item in response.json()]
    assert wrong_category_id not in [item["id"] for item in response.json()]

    descending = client.get(
        "/items",
        params={
            "categorie_id": category_id,
            "tri": "prix_decroissant",
        },
    )
    assert [item["id"] for item in descending.json()[:2]] == [
        expensive_id,
        cheap_matching_id,
    ]

    recent = client.get(
        "/items",
        params={"categorie_id": category_id, "tri": "plus_recent"},
    )
    assert recent.json()[0]["id"] == too_cheap_id


def test_ac_01_2_recherche_titre_description_et_tags(
    client: TestClient,
    client_alice: TestClient,
) -> None:
    title_match_id = _create_item(
        client_alice,
        "Batterie sans fil",
        12.0,
    )
    description_match_id = _create_item(
        client_alice,
        "Perceuse",
        12.0,
        description="Comprend une batterie rechargeable",
    )
    tag_match_id = _create_item(
        client_alice,
        "Perceuse compacte",
        12.0,
        tags=["batterie"],
    )
    _create_item(client_alice, "Tournevis", 5.0, description="Manuel")

    response = client.get("/items", params={"q": "batterie"})

    assert response.status_code == 200
    assert {item["id"] for item in response.json()} == {
        title_match_id,
        description_match_id,
        tag_match_id,
    }


def test_ac_01_3_exclut_reservation_active_chevauchante(
    client: TestClient,
    client_alice: TestClient,
    client_bob: TestClient,
) -> None:
    overlapping_id = _create_item(client_alice, "Chevauchement actif", 10.0)
    adjacent_id = _create_item(client_alice, "Période contiguë", 11.0)
    cancelled_id = _create_item(client_alice, "Réservation annulée", 12.0)

    overlapping = client_bob.post(
        "/reservations",
        json={
            "item_id": overlapping_id,
            "date_debut": "2027-01-13",
            "date_fin": "2027-01-16",
        },
    )
    adjacent = client_bob.post(
        "/reservations",
        json={
            "item_id": adjacent_id,
            "date_debut": "2027-01-09",
            "date_fin": "2027-01-12",
        },
    )
    cancelled = client_bob.post(
        "/reservations",
        json={
            "item_id": cancelled_id,
            "date_debut": "2027-01-13",
            "date_fin": "2027-01-16",
        },
    )
    assert overlapping.status_code == adjacent.status_code == cancelled.status_code == 201
    assert client_bob.post(
        f"/reservations/{cancelled.json()['id']}/annuler"
    ).status_code == 200

    response = client.get(
        "/items",
        params={"date_debut": "2027-01-12", "date_fin": "2027-01-15"},
    )

    assert response.status_code == 200
    returned_ids = {item["id"] for item in response.json()}
    assert overlapping_id not in returned_ids
    assert adjacent_id in returned_ids
    assert cancelled_id in returned_ids


@pytest.mark.parametrize(
    "query",
    [
        "prix_min=-1",
        "prix_min=11&prix_max=10",
        "date_debut=2027-01-10",
        "date_debut=2027-01-10&date_fin=2027-01-09",
        "date_debut=2027-01-10&date_fin=2027-01-10",
        "tri=alea",
    ],
)
def test_ac_01_4_refuse_filtres_invalides(
    client: TestClient,
    query: str,
) -> None:
    response = client.get(f"/items?{query}")

    assert response.status_code == 422


def test_ac_01_5_refuse_categorie_inexistante(client: TestClient) -> None:
    response = client.get("/items", params={"categorie_id": 999999})

    assert response.status_code == 404


def test_ac_01_6_retourne_liste_vide_sans_correspondance(
    client: TestClient,
) -> None:
    response = client.get("/items", params={"q": "aucune-correspondance"})

    assert response.status_code == 200
    assert response.json() == []
