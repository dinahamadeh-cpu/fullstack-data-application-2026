from datetime import date, datetime, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest
from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.security import create_access_token
from app.main import app
from app.models.message import Message
from app.models.reservation import Reservation
from app.models.user import User
from app.schemas.message import MessageCreate
from app.services.message import MessageService

MIGRATION_PATH = (
    Path(__file__).parents[1]
    / "alembic"
    / "versions"
    / "a92f4d671c30_create_messages.py"
)


def test_messages_migration_creates_constraints_and_is_reversible(
    db_session: Session,
) -> None:
    spec = spec_from_file_location("messages_migration", MIGRATION_PATH)
    assert spec is not None and spec.loader is not None
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)

    connection = db_session.connection()
    assert migration.down_revision == ("f6cc15a794c6", "ab17e4c92d60")
    connection.exec_driver_sql("DROP TABLE IF EXISTS messages")

    with Operations.context(MigrationContext.configure(connection)):
        migration.upgrade()

    inspector = inspect(connection)
    assert "messages" in inspector.get_table_names()
    assert {
        "id",
        "reservation_id",
        "auteur_id",
        "contenu",
        "created_at",
        "lu_at",
    } <= {column["name"] for column in inspector.get_columns("messages")}

    foreign_keys = inspector.get_foreign_keys("messages")
    assert any(
        constraint["name"] == "fk_messages_reservation_id_reservations"
        and constraint["referred_table"] == "reservations"
        and constraint["options"].get("ondelete") == "CASCADE"
        for constraint in foreign_keys
    )
    assert any(
        constraint["name"] == "fk_messages_auteur_id_users"
        and constraint["referred_table"] == "users"
        and constraint["options"].get("ondelete") == "CASCADE"
        for constraint in foreign_keys
    )
    assert any(
        constraint["name"] == "ck_messages_contenu_longueur"
        for constraint in inspector.get_check_constraints("messages")
    )
    assert {
        "ix_messages_auteur_id",
        "ix_messages_reservation_created_at_id",
    } <= {index["name"] for index in inspector.get_indexes("messages")}

    with Operations.context(MigrationContext.configure(connection)):
        migration.downgrade()

    assert "messages" not in inspect(connection).get_table_names()

    with Operations.context(MigrationContext.configure(connection)):
        migration.upgrade()

    assert "messages" in inspect(connection).get_table_names()


def test_message_is_deleted_with_reservation(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    reservation = Reservation(
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=date(2027, 1, 10),
        date_fin=date(2027, 1, 12),
    )
    db_session.add(reservation)
    db_session.flush()

    message = Message(
        reservation_id=reservation.id,
        auteur_id=bob.id,
        contenu="On se retrouve à 10 h.",
    )
    db_session.add(message)
    db_session.flush()
    message_id = message.id

    db_session.delete(reservation)
    db_session.flush()

    assert (
        db_session.scalar(select(Message.id).where(Message.id == message_id))
        is None
    )


def test_message_is_deleted_with_its_author(
    db_session: Session,
    admin: User,
    bob: User,
    item: dict,
) -> None:
    reservation = Reservation(
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=date(2027, 1, 10),
        date_fin=date(2027, 1, 12),
    )
    db_session.add(reservation)
    db_session.flush()

    message = Message(
        reservation_id=reservation.id,
        auteur_id=admin.id,
        contenu="Je peux vous aider.",
    )
    db_session.add(message)
    db_session.flush()
    message_id = message.id
    reservation_id = reservation.id

    db_session.delete(admin)
    db_session.flush()

    assert (
        db_session.scalar(select(Message.id).where(Message.id == message_id))
        is None
    )
    assert db_session.get(Reservation, reservation_id) is not None


@pytest.mark.parametrize("contenu", ["", " \t\n", "x" * 1001])
def test_message_schema_rejects_empty_or_overlong_content(
    contenu: str,
) -> None:
    with pytest.raises(ValidationError):
        MessageCreate(contenu=contenu)


def test_message_schema_trims_content_and_accepts_length_boundaries() -> None:
    assert MessageCreate(contenu="  Bonjour  ").contenu == "Bonjour"
    assert MessageCreate(contenu="x").contenu == "x"
    assert len(MessageCreate(contenu="x" * 1000).contenu) == 1000


def _create_reservation(
    db_session: Session,
    bob: User,
    item: dict,
    *,
    statut: str = "active",
) -> Reservation:
    reservation = Reservation(
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=date(2027, 1, 10),
        date_fin=date(2027, 1, 12),
        statut=statut,
    )
    db_session.add(reservation)
    db_session.flush()
    return reservation


def test_message_service_allows_participants_and_admin(
    db_session: Session,
    alice: User,
    bob: User,
    admin: User,
    item: dict,
) -> None:
    reservation = _create_reservation(db_session, bob, item)
    service = MessageService(db_session)

    borrower_message = service.create_message(
        reservation.id,
        MessageCreate(contenu="Bonjour"),
        bob,
    )
    owner_message = service.create_message(
        reservation.id,
        MessageCreate(contenu="À bientôt"),
        alice,
    )
    admin_message = service.create_message(
        reservation.id,
        MessageCreate(contenu="Je peux vous aider"),
        admin,
    )

    assert borrower_message.auteur_id == bob.id
    assert owner_message.auteur_id == alice.id
    assert admin_message.auteur_id == admin.id


def test_message_service_rejects_third_party_and_missing_reservation(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_reservation(db_session, bob, item)
    outsider = User(
        email="outsider@test.fr",
        display_name="Autre utilisateur",
        password_hash="hash",
    )
    db_session.add(outsider)
    db_session.flush()
    service = MessageService(db_session)

    with pytest.raises(ForbiddenError):
        service.get_messages(reservation.id, outsider)
    with pytest.raises(ForbiddenError):
        service.create_message(
            reservation.id,
            MessageCreate(contenu="Accès interdit"),
            outsider,
        )
    with pytest.raises(NotFoundError):
        service.get_messages(999999, bob)
    with pytest.raises(NotFoundError):
        service.create_message(
            999999,
            MessageCreate(contenu="Réservation absente"),
            bob,
        )


def test_opening_thread_marks_only_incoming_participant_messages_read(
    db_session: Session,
    alice: User,
    bob: User,
    admin: User,
    item: dict,
) -> None:
    reservation = _create_reservation(db_session, bob, item)
    created_at = datetime(2027, 1, 1, tzinfo=timezone.utc)
    owner_message = Message(
        reservation_id=reservation.id,
        auteur_id=alice.id,
        contenu="Message du propriétaire",
        created_at=created_at,
    )
    borrower_message = Message(
        reservation_id=reservation.id,
        auteur_id=bob.id,
        contenu="Message de l'emprunteur",
        created_at=created_at,
    )
    admin_message = Message(
        reservation_id=reservation.id,
        auteur_id=admin.id,
        contenu="Message d'administration",
        created_at=created_at,
    )
    db_session.add_all([owner_message, borrower_message, admin_message])
    db_session.flush()
    service = MessageService(db_session)

    messages = service.get_messages(reservation.id, bob)

    assert [message.id for message in messages] == sorted(
        message.id for message in messages
    )
    assert [message.contenu for message in messages] == [
        "Message du propriétaire",
        "Message de l'emprunteur",
        "Message d'administration",
    ]
    assert owner_message.lu_at is not None
    assert borrower_message.lu_at is None
    assert admin_message.lu_at is None
    assert service.count_unread_messages(reservation.id, bob) == 0
    assert service.count_unread_messages(reservation.id, alice) == 1
    assert service.count_unread_messages(reservation.id, admin) == 0


def test_admin_read_does_not_change_participant_read_state(
    db_session: Session,
    alice: User,
    bob: User,
    admin: User,
    item: dict,
) -> None:
    reservation = _create_reservation(db_session, bob, item)
    participant_message = Message(
        reservation_id=reservation.id,
        auteur_id=alice.id,
        contenu="Message non lu",
    )
    db_session.add(participant_message)
    db_session.flush()

    MessageService(db_session).get_messages(reservation.id, admin)

    db_session.refresh(participant_message)
    assert participant_message.lu_at is None


def test_cancelled_reservation_is_read_only(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_reservation(
        db_session,
        bob,
        item,
        statut="annulee",
    )
    existing_message = Message(
        reservation_id=reservation.id,
        auteur_id=alice.id,
        contenu="Historique conservé",
    )
    db_session.add(existing_message)
    db_session.flush()
    service = MessageService(db_session)

    assert service.get_messages(reservation.id, bob) == [existing_message]
    with pytest.raises(ConflictError):
        service.create_message(
            reservation.id,
            MessageCreate(contenu="Nouveau message"),
            bob,
        )


def test_messages_api_allows_participants_and_marks_incoming_read(
    db_session: Session,
    client_alice: TestClient,
    client_bob: TestClient,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_reservation(db_session, bob, item)

    owner_post = client_alice.post(
        f"/reservations/{reservation.id}/messages",
        json={"contenu": "Bonjour", "auteur_id": bob.id},
    )
    borrower_post = client_bob.post(
        f"/reservations/{reservation.id}/messages",
        json={"contenu": "À bientôt"},
    )

    assert owner_post.status_code == 201
    assert owner_post.json()["auteur_id"] == alice.id
    assert borrower_post.status_code == 201
    assert borrower_post.json()["auteur_id"] == bob.id

    history = client_bob.get(f"/reservations/{reservation.id}/messages")

    assert history.status_code == 200
    assert [message["contenu"] for message in history.json()] == [
        "Bonjour",
        "À bientôt",
    ]
    assert history.json()[0]["lu_at"] is not None
    assert history.json()[1]["lu_at"] is None


def test_messages_api_requires_authentication_and_forbids_third_party(
    db_session: Session,
    client: TestClient,
    client_bob: TestClient,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_reservation(db_session, bob, item)
    outsider = User(
        email="outsider-api@test.fr",
        display_name="Autre utilisateur",
        password_hash="hash",
    )
    db_session.add(outsider)
    db_session.flush()
    outsider_token, _ = create_access_token(outsider.id)

    assert client.get(
        f"/reservations/{reservation.id}/messages"
    ).status_code == 401
    assert client.post(
        f"/reservations/{reservation.id}/messages",
        json={"contenu": "Anonyme"},
    ).status_code == 401
    assert client.get(
        "/reservations/messages/non-lus",
        params={"item_id": item["id"]},
    ).status_code == 401
    assert client_bob.get(
        "/reservations/messages/non-lus",
        params={"item_id": item["id"]},
    ).status_code == 200

    with TestClient(
        app,
        headers={"Authorization": f"Bearer {outsider_token}"},
    ) as client_outsider:
        assert client_outsider.get(
            f"/reservations/{reservation.id}/messages"
        ).status_code == 403
        assert client_outsider.post(
            f"/reservations/{reservation.id}/messages",
            json={"contenu": "Accès interdit"},
        ).status_code == 403
        assert client_outsider.get(
            "/reservations/messages/non-lus",
            params={"item_id": item["id"]},
        ).json() == []


@pytest.mark.parametrize("contenu", ["", " \t\n", "x" * 1001])
def test_messages_api_rejects_invalid_content_without_persisting(
    db_session: Session,
    client_bob: TestClient,
    bob: User,
    item: dict,
    contenu: str,
) -> None:
    reservation = _create_reservation(db_session, bob, item)

    response = client_bob.post(
        f"/reservations/{reservation.id}/messages",
        json={"contenu": contenu},
    )

    assert response.status_code == 422
    assert db_session.scalars(
        select(Message).where(Message.reservation_id == reservation.id)
    ).all() == []


def test_messages_api_handles_missing_and_cancelled_reservations(
    db_session: Session,
    client_bob: TestClient,
    bob: User,
    alice: User,
    item: dict,
) -> None:
    missing = 999999
    assert client_bob.get(f"/reservations/{missing}/messages").status_code == 404
    assert client_bob.post(
        f"/reservations/{missing}/messages",
        json={"contenu": "Réservation absente"},
    ).status_code == 404

    reservation = _create_reservation(
        db_session,
        bob,
        item,
        statut="annulee",
    )
    existing_message = Message(
        reservation_id=reservation.id,
        auteur_id=alice.id,
        contenu="Historique conservé",
    )
    db_session.add(existing_message)
    db_session.flush()

    history = client_bob.get(
        f"/reservations/{reservation.id}/messages"
    )
    rejected_post = client_bob.post(
        f"/reservations/{reservation.id}/messages",
        json={"contenu": "Nouveau message"},
    )

    assert history.status_code == 200
    assert len(history.json()) == 1
    assert rejected_post.status_code == 409


def test_admin_can_read_and_post_without_marking_participant_messages_read(
    db_session: Session,
    client_admin: TestClient,
    client_bob: TestClient,
    admin: User,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_reservation(db_session, bob, item)
    participant_message = Message(
        reservation_id=reservation.id,
        auteur_id=alice.id,
        contenu="Message des participants",
    )
    db_session.add(participant_message)
    db_session.flush()

    history = client_admin.get(
        f"/reservations/{reservation.id}/messages"
    )
    response = client_admin.post(
        f"/reservations/{reservation.id}/messages",
        json={"contenu": "Message de modération"},
    )

    assert history.status_code == 200
    assert response.status_code == 201
    assert response.json()["auteur_id"] == admin.id
    db_session.refresh(participant_message)
    assert participant_message.lu_at is None
    assert client_admin.get(
        "/reservations/messages/non-lus",
        params={"item_id": item["id"]},
    ).json() == []


def test_unread_message_counts_are_scoped_to_participating_reservations(
    db_session: Session,
    client_bob: TestClient,
    client_alice: TestClient,
    client_admin: TestClient,
    bob: User,
    alice: User,
    admin: User,
    item: dict,
) -> None:
    reservation = _create_reservation(db_session, bob, item)
    incoming = Message(
        reservation_id=reservation.id,
        auteur_id=alice.id,
        contenu="Réponse",
    )
    own = Message(
        reservation_id=reservation.id,
        auteur_id=bob.id,
        contenu="Question",
    )
    admin_message = Message(
        reservation_id=reservation.id,
        auteur_id=admin.id,
        contenu="Note admin",
    )
    db_session.add_all([incoming, own, admin_message])
    db_session.flush()

    bob_counts = client_bob.get(
        "/reservations/messages/non-lus",
        params={"item_id": item["id"]},
    )
    owner_counts = client_alice.get(
        "/reservations/messages/non-lus",
        params={"item_id": item["id"]},
    )

    assert bob_counts.status_code == 200
    assert bob_counts.json() == [
        {"reservation_id": reservation.id, "nombre_non_lus": 1}
    ]
    assert owner_counts.json() == [
        {"reservation_id": reservation.id, "nombre_non_lus": 1}
    ]
    assert client_admin.get(
        "/reservations/messages/non-lus",
        params={"item_id": item["id"]},
    ).json() == []
