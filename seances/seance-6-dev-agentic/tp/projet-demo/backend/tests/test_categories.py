from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.item import Item
from app.models.user import User


def test_ac_02_1_admin_gere_categories(
    db_session: Session,
    client: TestClient,
    client_admin: TestClient,
    alice: User,
) -> None:
    created = client_admin.post("/categories", json={"nom": "  Outils  "})

    assert created.status_code == 201
    assert created.json()["nom"] == "Outils"
    category_id = created.json()["id"]

    item = Item(
        owner_id=alice.id,
        titre="Perceuse",
        tarif_jour=Decimal("12.00"),
        categorie_id=category_id,
    )
    db_session.add(item)
    db_session.flush()
    item_id = item.id

    renamed = client_admin.patch(
        f"/categories/{category_id}",
        json={"nom": "Bricolage"},
    )

    assert renamed.status_code == 200
    assert renamed.json()["nom"] == "Bricolage"
    assert client.get("/categories").json() == [
        {"id": category_id, "nom": "Bricolage"}
    ]

    deleted = client_admin.delete(f"/categories/{category_id}")

    assert deleted.status_code == 204
    db_session.refresh(item)
    assert db_session.get(Item, item_id) is item
    assert item.categorie_id is None


def test_ac_02_2_refuse_visiteur_et_membre(
    client: TestClient,
    client_alice: TestClient,
) -> None:
    payload = {"nom": "Outils"}

    assert client.post("/categories", json=payload).status_code == 401
    assert client_alice.post("/categories", json=payload).status_code == 403
    assert client.patch("/categories/1", json=payload).status_code == 401
    assert client_alice.patch("/categories/1", json=payload).status_code == 403
    assert client.delete("/categories/1").status_code == 401
    assert client_alice.delete("/categories/1").status_code == 403


def test_ac_02_3_refuse_doublon_normalise(client_admin: TestClient) -> None:
    first = client_admin.post("/categories", json={"nom": "Bricolage"})
    duplicate = client_admin.post("/categories", json={"nom": "  BRICOLAGE  "})

    assert first.status_code == 201
    assert duplicate.status_code == 409


def test_ac_02_4_refuse_nom_vide_et_categorie_absente(
    client_admin: TestClient,
) -> None:
    empty_name = client_admin.post("/categories", json={"nom": "   "})
    missing_update = client_admin.patch(
        "/categories/999999",
        json={"nom": "Outils"},
    )
    missing_delete = client_admin.delete("/categories/999999")

    assert empty_name.status_code == 422
    assert missing_update.status_code == 404
    assert missing_delete.status_code == 404
