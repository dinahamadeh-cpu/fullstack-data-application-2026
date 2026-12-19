from datetime import date
from decimal import Decimal
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest
import httpx
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import delete, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient

from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    InvalidInputError,
    NotFoundError,
)
from app.models.demande_urgente import DemandeUrgente
from app.models.item import Item
from app.models.signalement import Signalement
from app.models.user import User
from app.schemas.proposition_pret import PropositionPretCreate
from app.schemas.reservation import ReservationCreate
from app.services.demande_urgente import DemandeUrgenteService
from app.services.item import ItemService
from app.services.reservation import ReservationService
from app.services.signalement import SignalementService

MIGRATION_PATH = (
    Path(__file__).parents[1]
    / "alembic"
    / "versions"
    / "c6e8f91a2d4b_create_signalements_and_suspension.py"
)


def test_signalement_migration_cree_contraintes_et_est_reversible(
    db_session: Session,
) -> None:
    spec = spec_from_file_location("signalement_migration", MIGRATION_PATH)
    assert spec is not None and spec.loader is not None
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)

    connection = db_session.connection()
    assert migration.down_revision == "a92f4d671c30"
    connection.exec_driver_sql("DROP TABLE signalements")
    connection.exec_driver_sql("ALTER TABLE items DROP COLUMN suspendue")

    with Operations.context(MigrationContext.configure(connection)):
        migration.upgrade()

    inspector = inspect(connection)
    assert "signalements" in inspector.get_table_names()
    assert "suspendue" in {
        column["name"] for column in inspector.get_columns("items")
    }

    columns = {column["name"] for column in inspector.get_columns("signalements")}
    assert {
        "id",
        "reporter_id",
        "item_id",
        "motif",
        "commentaire",
        "statut",
        "created_at",
        "traite_at",
    } <= columns

    unique_constraints = inspector.get_unique_constraints("signalements")
    assert any(
        constraint["name"] == "uq_signalements_reporter_item"
        and constraint["column_names"] == ["reporter_id", "item_id"]
        for constraint in unique_constraints
    )

    check_constraints = inspector.get_check_constraints("signalements")
    assert {
        constraint["name"] for constraint in check_constraints
    } >= {
        "ck_signalements_motif_valide",
        "ck_signalements_commentaire_longueur",
        "ck_signalements_statut_valide",
    }

    foreign_keys = inspector.get_foreign_keys("signalements")
    assert any(
        constraint["name"] == "fk_signalements_reporter_id_users"
        and constraint["constrained_columns"] == ["reporter_id"]
        and constraint["referred_table"] == "users"
        and constraint["options"].get("ondelete") == "CASCADE"
        for constraint in foreign_keys
    )
    assert any(
        constraint["name"] == "fk_signalements_item_id_items"
        and constraint["constrained_columns"] == ["item_id"]
        and constraint["referred_table"] == "items"
        and constraint["options"].get("ondelete") == "CASCADE"
        for constraint in foreign_keys
    )

    indexes = inspector.get_indexes("signalements")
    assert any(
        index["name"] == "ix_signalements_statut_created_at_id"
        and index["column_names"] == ["statut", "created_at", "id"]
        for index in indexes
    )

    with Operations.context(MigrationContext.configure(connection)):
        migration.downgrade()

    assert "signalements" not in inspect(connection).get_table_names()
    assert "suspendue" not in {
        column["name"] for column in inspect(connection).get_columns("items")
    }

    with Operations.context(MigrationContext.configure(connection)):
        migration.upgrade()

    assert "signalements" in inspect(connection).get_table_names()


def test_signalement_contrainte_unique_reporter_item(
    db_session: Session,
    alice: User,
    item: dict,
) -> None:
    first = Signalement(
        reporter_id=alice.id,
        item_id=item["id"],
        motif="arnaque",
        commentaire="Annonce suspecte",
    )
    db_session.add(first)
    db_session.flush()

    duplicate = Signalement(
        reporter_id=alice.id,
        item_id=item["id"],
        motif="autre",
        commentaire="Nouveau commentaire",
    )
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(duplicate)
            db_session.flush()

    assert db_session.scalar(
        select(Signalement.id).where(
            Signalement.reporter_id == alice.id,
            Signalement.item_id == item["id"],
        )
    ) == first.id


def test_signalement_suppression_cascade_avec_item(
    db_session: Session,
    alice: User,
    item: dict,
) -> None:
    signalement = Signalement(
        reporter_id=alice.id,
        item_id=item["id"],
        motif="comportement",
        commentaire="Comportement abusif lié à cette annonce",
    )
    db_session.add(signalement)
    db_session.flush()
    signalement_id = signalement.id

    db_session.execute(delete(Item).where(Item.id == item["id"]))
    db_session.flush()

    assert db_session.scalar(
        select(Signalement.id).where(Signalement.id == signalement_id)
    ) is None


def test_nouvelle_annonce_nest_pas_suspendue_par_defaut(
    db_session: Session,
    item: dict,
) -> None:
    stored_item = db_session.get(Item, item["id"])

    assert stored_item is not None
    assert stored_item.suspendue is False


def test_signalement_service_cree_et_normalise_un_signalement(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    signalement = SignalementService(db_session).create_signalement(
        item_id=item["id"],
        reporter_id=bob.id,
        motif="arnaque",
        commentaire="  Annonce suspecte  ",
    )

    assert signalement.reporter_id == bob.id
    assert signalement.item_id == item["id"]
    assert signalement.motif == "arnaque"
    assert signalement.commentaire == "Annonce suspecte"
    assert signalement.statut == "en_attente"
    assert signalement.traite_at is None


def test_signalement_service_refuse_auto_signalement_et_annonce_absente(
    db_session: Session,
    alice: User,
    item: dict,
) -> None:
    service = SignalementService(db_session)

    with pytest.raises(ForbiddenError):
        service.create_signalement(
            item_id=item["id"],
            reporter_id=alice.id,
            motif="arnaque",
            commentaire="Annonce suspecte",
        )
    with pytest.raises(NotFoundError):
        service.create_signalement(
            item_id=999999,
            reporter_id=alice.id,
            motif="arnaque",
            commentaire="Annonce suspecte",
        )


@pytest.mark.parametrize(
    ("motif", "commentaire"),
    [
        ("inconnu", "Annonce suspecte"),
        ("arnaque", ""),
        ("arnaque", "   "),
        ("arnaque", "x" * 501),
    ],
)
def test_signalement_service_refuse_donnees_invalides(
    db_session: Session,
    bob: User,
    item: dict,
    motif: str,
    commentaire: str,
) -> None:
    with pytest.raises(InvalidInputError):
        SignalementService(db_session).create_signalement(
            item_id=item["id"],
            reporter_id=bob.id,
            motif=motif,
            commentaire=commentaire,
        )


def test_signalement_service_refuse_doublon_meme_apres_traitement(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    service = SignalementService(db_session)
    first = service.create_signalement(
        item_id=item["id"],
        reporter_id=bob.id,
        motif="arnaque",
        commentaire="Annonce suspecte",
    )
    service.traiter_signalement(first.id, decision="rejete")

    with pytest.raises(ConflictError):
        service.create_signalement(
            item_id=item["id"],
            reporter_id=bob.id,
            motif="autre",
            commentaire="Autre motif",
        )


def test_signalement_service_traite_une_seule_fois_et_suspend_si_valide(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    service = SignalementService(db_session)
    signalement = service.create_signalement(
        item_id=item["id"],
        reporter_id=bob.id,
        motif="objet_interdit",
        commentaire="Cet objet est interdit",
    )

    processed = service.traiter_signalement(
        signalement.id,
        decision="valide",
        suspendre_annonce=True,
    )
    stored_item = db_session.get(Item, item["id"])

    assert processed.statut == "valide"
    assert processed.traite_at is not None
    assert stored_item is not None and stored_item.suspendue is True
    with pytest.raises(ConflictError):
        service.traiter_signalement(signalement.id, decision="rejete")


def test_signalement_service_rejette_sans_suspendre_et_refuse_combinaison_invalide(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    service = SignalementService(db_session)
    signalement = service.create_signalement(
        item_id=item["id"],
        reporter_id=bob.id,
        motif="comportement",
        commentaire="Comportement abusif",
    )

    with pytest.raises(InvalidInputError):
        service.traiter_signalement(
            signalement.id,
            decision="rejete",
            suspendre_annonce=True,
        )
    assert signalement.statut == "en_attente"

    service.traiter_signalement(signalement.id, decision="rejete")
    stored_item = db_session.get(Item, item["id"])
    assert signalement.statut == "rejete"
    assert stored_item is not None and stored_item.suspendue is False


def test_signalement_service_refuse_dossier_absent(
    db_session: Session,
) -> None:
    with pytest.raises(NotFoundError):
        SignalementService(db_session).traiter_signalement(
            999999,
            decision="valide",
        )


def test_annonce_suspendue_est_exclue_des_listes_et_details_publics(
    db_session: Session,
    item: dict,
) -> None:
    stored_item = db_session.get(Item, item["id"])
    assert stored_item is not None
    stored_item.suspendue = True
    db_session.flush()

    assert ItemService(db_session).list_items() == []
    with pytest.raises(NotFoundError):
        ItemService(db_session).get_public_item(item["id"])


def test_reservation_refusee_pour_une_annonce_suspendue(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    stored_item = db_session.get(Item, item["id"])
    assert stored_item is not None
    stored_item.suspendue = True
    db_session.flush()

    with pytest.raises(ConflictError):
        ReservationService(db_session).create_reservation(
            ReservationCreate(
                item_id=item["id"],
                date_debut=date(2027, 1, 10),
                date_fin=date(2027, 1, 12),
            ),
            borrower_id=bob.id,
        )


def test_proposition_urgente_refusee_pour_une_annonce_suspendue(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    demande = DemandeUrgente(
        demandeur_id=bob.id,
        titre="Besoin d'une caméra",
        date_debut=date(2027, 1, 10),
        date_fin=date(2027, 1, 12),
        budget_max_jour=Decimal("100.00"),
    )
    db_session.add(demande)
    db_session.flush()

    stored_item = db_session.get(Item, item["id"])
    assert stored_item is not None
    stored_item.suspendue = True
    db_session.flush()

    with pytest.raises(ConflictError):
        DemandeUrgenteService(db_session).create_proposition(
            demande.id,
            PropositionPretCreate(item_id=item["id"]),
            preteur_id=alice.id,
        )


def _soumettre_signalement(
    client: TestClient,
    item_id: int,
) -> httpx.Response:
    return client.post(
        f"/items/{item_id}/signalements",
        json={
            "motif": "arnaque",
            "commentaire": "Annonce suspecte",
        },
    )


def test_ac_01_1_creer_signalement_valide(
    client_bob: TestClient,
    bob: User,
    item: dict,
) -> None:
    response = _soumettre_signalement(client_bob, item["id"])

    assert response.status_code == 201
    data = response.json()
    assert data["item"] == {
        "id": item["id"],
        "titre": "Caméra Sony",
        "suspendue": False,
    }
    assert data["reporter"] == {"id": bob.id, "display_name": "Bob"}
    assert data["motif"] == "arnaque"
    assert data["commentaire"] == "Annonce suspecte"
    assert data["statut"] == "en_attente"
    assert data["traite_at"] is None
    assert "email" not in data["reporter"]


def test_ac_01_2_refuser_signalement_anonyme(
    client: TestClient,
    item: dict,
) -> None:
    assert _soumettre_signalement(client, item["id"]).status_code == 401


def test_ac_01_3_refuser_auto_signalement_403(
    client_alice: TestClient,
    item: dict,
) -> None:
    assert _soumettre_signalement(client_alice, item["id"]).status_code == 403


@pytest.mark.parametrize("decision", ["valide", "rejete"])
def test_ac_01_4_refuser_doublon_meme_apres_decision(
    client_bob: TestClient,
    client_admin: TestClient,
    item: dict,
    decision: str,
) -> None:
    created = _soumettre_signalement(client_bob, item["id"])
    assert created.status_code == 201

    processed = client_admin.patch(
        f"/signalements/{created.json()['id']}/traiter",
        json={"decision": decision},
    )
    assert processed.status_code == 200

    duplicate = _soumettre_signalement(client_bob, item["id"])
    assert duplicate.status_code == 409


def test_ac_01_5_refuser_annonce_absente_motif_invalide_et_commentaire_absent(
    client_bob: TestClient,
    item: dict,
) -> None:
    missing_item = client_bob.post(
        "/items/999999/signalements",
        json={"motif": "arnaque", "commentaire": "Annonce suspecte"},
    )
    invalid_reason = client_bob.post(
        f"/items/{item['id']}/signalements",
        json={"motif": "inconnu", "commentaire": "Annonce suspecte"},
    )
    missing_comment = client_bob.post(
        f"/items/{item['id']}/signalements",
        json={"motif": "autre"},
    )
    blank_comment = client_bob.post(
        f"/items/{item['id']}/signalements",
        json={"motif": "autre", "commentaire": "   "},
    )
    long_comment = client_bob.post(
        f"/items/{item['id']}/signalements",
        json={"motif": "autre", "commentaire": "x" * 501},
    )

    assert missing_item.status_code == 404
    assert invalid_reason.status_code == 422
    assert missing_comment.status_code == 422
    assert blank_comment.status_code == 422
    assert long_comment.status_code == 422


def test_ac_02_1_admin_liste_dossiers_et_details(
    client_bob: TestClient,
    client_admin: TestClient,
    item: dict,
) -> None:
    created = _soumettre_signalement(client_bob, item["id"])
    assert created.status_code == 201
    processed = client_admin.patch(
        f"/signalements/{created.json()['id']}/traiter",
        json={"decision": "valide"},
    )
    assert processed.status_code == 200

    response = client_admin.get("/signalements")
    pending = client_admin.get("/signalements?statut=en_attente")

    assert response.status_code == 200
    assert len(response.json()) == 1
    entry = response.json()[0]
    assert entry["id"] == created.json()["id"]
    assert entry["reporter"]["display_name"] == "Bob"
    assert entry["item"]["titre"] == "Caméra Sony"
    assert entry["motif"] == "arnaque"
    assert entry["commentaire"] == "Annonce suspecte"
    assert entry["statut"] == "valide"
    assert pending.status_code == 200
    assert pending.json() == []


def test_ac_02_2_valider_dossier_en_attente(
    client_bob: TestClient,
    client_admin: TestClient,
    item: dict,
) -> None:
    created = _soumettre_signalement(client_bob, item["id"])
    response = client_admin.patch(
        f"/signalements/{created.json()['id']}/traiter",
        json={"decision": "valide"},
    )

    assert response.status_code == 200
    assert response.json()["statut"] == "valide"
    assert response.json()["traite_at"] is not None
    assert response.json()["item"]["suspendue"] is False


def test_ac_02_3_rejeter_dossier_en_attente(
    client_bob: TestClient,
    client_admin: TestClient,
    item: dict,
) -> None:
    created = _soumettre_signalement(client_bob, item["id"])
    response = client_admin.patch(
        f"/signalements/{created.json()['id']}/traiter",
        json={"decision": "rejete"},
    )

    assert response.status_code == 200
    assert response.json()["statut"] == "rejete"
    assert response.json()["item"]["suspendue"] is False


def test_ac_02_4_refuser_liste_et_traitement_member(
    client: TestClient,
    client_alice: TestClient,
    item: dict,
) -> None:
    assert client.get("/signalements").status_code == 401
    assert client_alice.get("/signalements").status_code == 403
    assert client.patch(
        "/signalements/1/traiter",
        json={"decision": "valide", "suspendre_annonce": True},
    ).status_code == 401
    assert client_alice.patch(
        "/signalements/1/traiter",
        json={"decision": "valide", "suspendre_annonce": True},
    ).status_code == 403


def test_ac_02_5_refuser_retraitement(
    client_bob: TestClient,
    client_admin: TestClient,
    item: dict,
) -> None:
    created = _soumettre_signalement(client_bob, item["id"])
    path = f"/signalements/{created.json()['id']}/traiter"
    assert client_admin.patch(path, json={"decision": "valide"}).status_code == 200

    repeated = client_admin.patch(path, json={"decision": "rejete"})

    assert repeated.status_code == 409
    assert repeated.json()["detail"]
    assert client_admin.get("/signalements").json()[0]["statut"] == "valide"


def test_ac_02_6_refuser_dossier_absent(
    client_admin: TestClient,
) -> None:
    response = client_admin.patch(
        "/signalements/999999/traiter",
        json={"decision": "valide"},
    )

    assert response.status_code == 404


def test_ac_03_1_rejet_ne_suspend_pas_annonce(
    client_bob: TestClient,
    client_admin: TestClient,
    client: TestClient,
    item: dict,
) -> None:
    created = _soumettre_signalement(client_bob, item["id"])
    response = client_admin.patch(
        f"/signalements/{created.json()['id']}/traiter",
        json={"decision": "rejete"},
    )

    assert response.status_code == 200
    assert response.json()["item"]["suspendue"] is False
    assert client.get(f"/items/{item['id']}").status_code == 200


def test_ac_03_2_valider_suspend_annonce_et_bloque_acces_et_reservation(
    client_bob: TestClient,
    client_admin: TestClient,
    client: TestClient,
    item: dict,
) -> None:
    created = _soumettre_signalement(client_bob, item["id"])
    response = client_admin.patch(
        f"/signalements/{created.json()['id']}/traiter",
        json={"decision": "valide", "suspendre_annonce": True},
    )
    assert response.status_code == 200
    assert response.json()["statut"] == "valide"
    assert response.json()["item"]["suspendue"] is True

    public_items = client.get("/items")
    hidden_detail = client.get(f"/items/{item['id']}")
    hidden_estimate = client.get(
        f"/items/{item['id']}/estimation",
        params={"date_debut": "2027-01-10", "date_fin": "2027-01-12"},
    )
    reservation = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": "2027-01-10",
            "date_fin": "2027-01-12",
        },
    )

    assert all(entry["id"] != item["id"] for entry in public_items.json())
    assert hidden_detail.status_code == 404
    assert hidden_estimate.status_code == 404
    assert reservation.status_code == 409


def test_ac_03_2_rejeter_ne_peut_pas_suspendre(
    client_bob: TestClient,
    client_admin: TestClient,
    item: dict,
) -> None:
    created = _soumettre_signalement(client_bob, item["id"])
    response = client_admin.patch(
        f"/signalements/{created.json()['id']}/traiter",
        json={"decision": "rejete", "suspendre_annonce": True},
    )

    assert response.status_code == 422
    assert client_admin.get("/signalements").json()[0]["statut"] == "en_attente"


def test_ac_03_3_refuser_suspension_par_member(
    client_bob: TestClient,
    client_alice: TestClient,
    client_admin: TestClient,
    item: dict,
) -> None:
    created = _soumettre_signalement(client_bob, item["id"])
    response = client_alice.patch(
        f"/signalements/{created.json()['id']}/traiter",
        json={"decision": "valide", "suspendre_annonce": True},
    )

    assert response.status_code == 403
    assert client_admin.get("/signalements").json()[0]["statut"] == "en_attente"
