from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import InvalidInputError
from app.models.item import Item
from app.models.user import User
from app.repositories.item import ItemRepository
from app.schemas.item import ItemCreate, ItemUpdate
from app.services.item import ItemService


def test_item_model_refuse_regles_tarifaires_hors_limites(
    db_session: Session,
    alice: User,
) -> None:
    regles_invalides = [
        {"remise_3j_pct": Decimal("-0.01")},
        {"remise_3j_pct": Decimal("100")},
        {"remise_7j_pct": Decimal("-0.01")},
        {"remise_7j_pct": Decimal("100")},
        {
            "remise_3j_pct": Decimal("20"),
            "remise_7j_pct": Decimal("19.99"),
        },
        {"forfait_weekend": Decimal("0")},
        {"forfait_weekend": Decimal("-0.01")},
    ]

    for regles in regles_invalides:
        with pytest.raises(IntegrityError):
            with db_session.begin_nested():
                db_session.add(
                    Item(
                        owner_id=alice.id,
                        titre="Objet avec règle invalide",
                        tarif_jour=Decimal("10.00"),
                        **regles,
                    )
                )
                db_session.flush()


@pytest.mark.parametrize(
    "regles",
    [
        {"remise_3j_pct": "-0.01"},
        {"remise_3j_pct": "100"},
        {"remise_7j_pct": "-0.01"},
        {"remise_7j_pct": "100"},
        {"remise_3j_pct": "20", "remise_7j_pct": "19.99"},
        {"forfait_weekend": "0"},
        {"forfait_weekend": "-0.01"},
    ],
)
def test_item_schemas_refusent_regles_tarifaires_invalides(
    regles: dict[str, str],
) -> None:
    with pytest.raises(ValidationError):
        ItemCreate(titre="Objet", tarif_jour=Decimal("10.00"), **regles)

    with pytest.raises(ValidationError):
        ItemUpdate(**regles)


def test_item_service_update_valide_paliers_avec_valeurs_existantes(
    db_session: Session,
    alice: User,
    item: dict,
) -> None:
    item_model = db_session.get(Item, item["id"])
    assert item_model is not None
    item_model.remise_3j_pct = Decimal("20")
    item_model.remise_7j_pct = Decimal("35")
    db_session.flush()

    with pytest.raises(InvalidInputError):
        ItemService(db_session).update_item(
            item_model.id,
            ItemUpdate(remise_7j_pct=Decimal("10")),
            user_id=alice.id,
        )

    assert item_model.remise_7j_pct == Decimal("35.00")


def test_create_item(client_alice: TestClient) -> None:
    payload = {
        "titre": "Caméra Sony",
        "description": "Caméra pour tournage",
        "tarif_jour": 25.0,
        "disponible": True,
    }

    response = client_alice.post("/items", json=payload)

    assert response.status_code == 201

    data = response.json()

    assert isinstance(data["id"], int)
    assert data["titre"] == "Caméra Sony"
    assert data["description"] == "Caméra pour tournage"
    assert Decimal(str(data["tarif_jour"])) == Decimal("25.00")
    assert data["disponible"] is True


def test_ac_03_1_associe_categorie_facultative_et_tags(
    client_alice: TestClient,
    client_admin: TestClient,
) -> None:
    category_response = client_admin.post(
        "/categories",
        json={"nom": "Bricolage"},
    )
    category_id = category_response.json()["id"]

    created = client_alice.post(
        "/items",
        json={
            "titre": "Perceuse",
            "tarif_jour": 12.0,
            "categorie_id": category_id,
            "tags": ["batterie", "sans-fil"],
        },
    )

    assert created.status_code == 201
    assert created.json()["categorie"] == {
        "id": category_id,
        "nom": "Bricolage",
    }
    assert {tag["nom"] for tag in created.json()["tags"]} == {
        "batterie",
        "sans-fil",
    }

    updated = client_alice.patch(
        f"/items/{created.json()['id']}",
        json={"categorie_id": None, "tags": []},
    )

    assert updated.status_code == 200
    assert updated.json()["categorie"] is None
    assert updated.json()["tags"] == []


def test_ac_03_2_normalise_et_dedoublonne_tags(
    client_alice: TestClient,
) -> None:
    response = client_alice.post(
        "/items",
        json={
            "titre": "Perceuse",
            "tarif_jour": 12.0,
            "tags": [" Batterie ", "BATTERIE", "Sans fil"],
        },
    )

    assert response.status_code == 201
    assert {tag["nom"] for tag in response.json()["tags"]} == {
        "batterie",
        "sans fil",
    }


def test_ac_03_3_refuse_modification_par_un_tiers(
    client_alice: TestClient,
    client_bob: TestClient,
    client_admin: TestClient,
) -> None:
    category_response = client_admin.post(
        "/categories",
        json={"nom": "Bricolage"},
    )
    item_response = client_alice.post(
        "/items",
        json={"titre": "Perceuse", "tarif_jour": 12.0},
    )

    response = client_bob.patch(
        f"/items/{item_response.json()['id']}",
        json={
            "categorie_id": category_response.json()["id"],
            "tags": ["batterie"],
        },
    )
    unchanged = client_alice.get(f"/items/{item_response.json()['id']}")

    assert response.status_code == 403
    assert unchanged.json()["categorie"] is None
    assert unchanged.json()["tags"] == []


def test_ac_03_4_refuse_categorie_absente_ou_trop_de_tags(
    client_alice: TestClient,
) -> None:
    missing_category = client_alice.post(
        "/items",
        json={
            "titre": "Perceuse",
            "tarif_jour": 12.0,
            "categorie_id": 999999,
        },
    )
    too_many_tags = client_alice.post(
        "/items",
        json={
            "titre": "Perceuse",
            "tarif_jour": 12.0,
            "tags": [f"tag-{index}" for index in range(11)],
        },
    )
    too_long_tag = client_alice.post(
        "/items",
        json={
            "titre": "Perceuse",
            "tarif_jour": 12.0,
            "tags": ["x" * 51],
        },
    )

    assert missing_category.status_code == 404
    assert too_many_tags.status_code == 422
    assert too_long_tag.status_code == 422
def test_ac_01_1_creer_et_modifier_regles_tarifaires_item(
    client_alice: TestClient,
    item: dict,
) -> None:
    created = client_alice.post(
        "/items",
        json={
            "titre": "Objet à tarif dégressif",
            "tarif_jour": "10.00",
            "remise_3j_pct": "20",
            "remise_7j_pct": "35",
            "forfait_weekend": "25.00",
        },
    )
    assert created.status_code == 201
    assert created.json()["remise_3j_pct"] == "20.00"
    assert created.json()["remise_7j_pct"] == "35.00"
    assert created.json()["forfait_weekend"] == "25.00"

    updated = client_alice.patch(
        f"/items/{item['id']}",
        json={
            "remise_3j_pct": "25",
            "remise_7j_pct": "40",
            "forfait_weekend": "30.00",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["remise_3j_pct"] == "25.00"
    assert updated.json()["remise_7j_pct"] == "40.00"
    assert updated.json()["forfait_weekend"] == "30.00"


def test_ac_01_2_modifier_regles_tarifaires_refuse_anonyme_et_non_proprietaire(
    client: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    payload = {"remise_3j_pct": "20"}

    anonymous_response = client.patch(f"/items/{item['id']}", json=payload)
    other_owner_response = client_bob.patch(
        f"/items/{item['id']}",
        json=payload,
    )

    assert anonymous_response.status_code == 401
    assert other_owner_response.status_code == 403


def test_ac_01_3_regles_tarifaires_incoherentes_retourne_422(
    client_alice: TestClient,
    item: dict,
) -> None:
    invalid_create_rules = (
        {"remise_3j_pct": "-0.01"},
        {"remise_3j_pct": "100"},
        {"remise_7j_pct": "-0.01"},
        {"remise_7j_pct": "100"},
        {"forfait_weekend": "0"},
        {"forfait_weekend": "-0.01"},
        {"remise_3j_pct": "20", "remise_7j_pct": "19.99"},
    )
    for index, rules in enumerate(invalid_create_rules):
        response = client_alice.post(
            "/items",
            json={
                "titre": f"Objet tarif invalide {index}",
                "tarif_jour": "10.00",
                **rules,
            },
        )
        assert response.status_code == 422

    configured = client_alice.patch(
        f"/items/{item['id']}",
        json={"remise_3j_pct": "20", "remise_7j_pct": "35"},
    )
    assert configured.status_code == 200

    invalid_partial_update = client_alice.patch(
        f"/items/{item['id']}",
        json={"remise_7j_pct": "15"},
    )
    assert invalid_partial_update.status_code == 422
    assert client_alice.get(f"/items/{item['id']}").json()["remise_7j_pct"] == "35.00"


def test_list_items(client: TestClient, client_alice: TestClient) -> None:
    client_alice.post(
        "/items",
        json={
            "titre": "Caméra Sony",
            "description": "Caméra pour tournage",
            "tarif_jour": 25.0,
            "disponible": True,
        },
    )

    client_alice.post(
        "/items",
        json={
            "titre": "Trépied",
            "description": "Trépied vidéo",
            "tarif_jour": 10.0,
            "disponible": False,
        },
    )

    response = client.get("/items")

    assert response.status_code == 200

    titres = [item["titre"] for item in response.json()]

    assert "Caméra Sony" in titres
    assert "Trépied" in titres


def test_list_items_filters(client: TestClient, client_alice: TestClient) -> None:
    client_alice.post(
        "/items",
        json={
            "titre": "Caméra Sony",
            "description": "Caméra professionnelle",
            "tarif_jour": 25.0,
            "disponible": True,
        },
    )

    client_alice.post(
        "/items",
        json={
            "titre": "Trépied vidéo",
            "description": "Support pour caméra",
            "tarif_jour": 10.0,
            "disponible": False,
        },
    )

    client_alice.post(
        "/items",
        json={
            "titre": "Microphone",
            "description": "Micro professionnel",
            "tarif_jour": 15.0,
            "disponible": True,
        },
    )

    response = client.get("/items?q=caméra")
    assert response.status_code == 200
    titres_q = [i["titre"] for i in response.json()]
    assert "Caméra Sony" in titres_q
    assert "Trépied vidéo" in titres_q

    response = client.get("/items?disponible=true")
    assert response.status_code == 200
    assert all(i["disponible"] is True for i in response.json())

    response = client.get("/items?disponible=false")
    assert response.status_code == 200
    assert all(i["disponible"] is False for i in response.json())
    assert any(i["titre"] == "Trépied vidéo" for i in response.json())

    response = client.get("/items?q=caméra")
    assert response.status_code == 200
    titres_q = [i["titre"] for i in response.json()]
    assert "Caméra Sony" in titres_q


def test_list_items_filtre_par_owner_id(
    db_session: Session,
    alice: User,
    bob: User,
) -> None:
    alice_item = Item(
        owner_id=alice.id,
        titre="Objet Alice",
        tarif_jour=Decimal("12.00"),
        disponible=True,
    )
    bob_item = Item(
        owner_id=bob.id,
        titre="Objet Bob",
        tarif_jour=Decimal("15.00"),
        disponible=True,
    )
    db_session.add_all([alice_item, bob_item])
    db_session.flush()

    repository = ItemRepository(db_session)

    assert repository.list(owner_id=alice.id) == [alice_item]
    assert repository.list(owner_id=bob.id) == [bob_item]
    assert repository.list() == [alice_item, bob_item]
    assert ItemService(db_session).list_items(owner_id=alice.id) == [alice_item]


def test_list_items_filtre_par_owner_id_api(
    client: TestClient,
    client_alice: TestClient,
    client_bob: TestClient,
    alice: User,
    bob: User,
) -> None:
    alice_item = client_alice.post(
        "/items",
        json={
            "titre": "Objet Alice API",
            "tarif_jour": 12.0,
            "disponible": True,
        },
    )
    bob_item = client_bob.post(
        "/items",
        json={
            "titre": "Objet Bob API",
            "tarif_jour": 15.0,
            "disponible": True,
        },
    )
    assert alice_item.status_code == 201
    assert bob_item.status_code == 201

    filtered = client.get(f"/items?owner_id={alice.id}")
    assert filtered.status_code == 200
    assert [entry["id"] for entry in filtered.json()] == [alice_item.json()["id"]]

    unfiltered = client.get("/items")
    assert unfiltered.status_code == 200
    listed_ids = {entry["id"] for entry in unfiltered.json()}
    assert alice_item.json()["id"] in listed_ids
    assert bob_item.json()["id"] in listed_ids
    assert client.get("/items?owner_id=0").status_code == 422


def test_get_item(client: TestClient, item: dict) -> None:
    item_id = item["id"]

    response = client.get(f"/items/{item_id}")

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == item_id
    assert data["titre"] == "Caméra Sony"
    assert Decimal(str(data["tarif_jour"])) == Decimal("25.00")


def test_get_item_not_found(client: TestClient) -> None:
    response = client.get("/items/999999")

    assert response.status_code == 404


def test_patch_item(client_alice: TestClient, item: dict) -> None:
    item_id = item["id"]

    response = client_alice.patch(
        f"/items/{item_id}",
        json={
            "tarif_jour": 30.0,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == item_id
    assert data["titre"] == "Caméra Sony"
    assert data["description"] == "Caméra pour tournage"
    assert Decimal(str(data["tarif_jour"])) == Decimal("30.00")
    assert data["disponible"] is True


def test_delete_item(client: TestClient, client_alice: TestClient, item: dict) -> None:
    item_id = item["id"]

    response = client_alice.delete(f"/items/{item_id}")

    assert response.status_code == 204

    response = client.get(f"/items/{item_id}")

    assert response.status_code == 404


def test_patch_item_not_found(client_alice: TestClient) -> None:
    response = client_alice.patch(
        "/items/999999",
        json={
            "tarif_jour": 30.0,
        },
    )

    assert response.status_code == 404


def test_delete_item_not_found(client_alice: TestClient) -> None:
    response = client_alice.delete("/items/999999")

    assert response.status_code == 404