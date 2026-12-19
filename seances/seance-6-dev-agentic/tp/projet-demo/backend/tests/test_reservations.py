from datetime import date
from decimal import Decimal
import json

from fastapi.testclient import TestClient

from app.models.item import Item
from app.models.reservation import Reservation
from app.models.user import User
from app.schemas.reservation import ReservationCreate
from app.services.reservation import (
    ReservationService,
    calculer_tarif_reservation,
)
from app.core.exceptions import ConflictError
import pytest


def test_calculer_tarif_reservation_applique_paliers_et_arrondi_decimal() -> None:
    def calculer(duree: int) -> Decimal:
        return calculer_tarif_reservation(
            date_debut=date(2027, 1, 4),
            date_fin=date(2027, 1, 4 + duree),
            tarif_jour=Decimal("10.00"),
            remise_3j_pct=Decimal("20"),
            remise_7j_pct=Decimal("35"),
            forfait_weekend=None,
        )[0]

    assert calculer(2) == Decimal("20.00")
    assert calculer(3) == Decimal("24.00")
    assert calculer(6) == Decimal("48.00")
    assert calculer(7) == Decimal("45.50")

    rounded_total, details = calculer_tarif_reservation(
        date_debut=date(2027, 1, 4),
        date_fin=date(2027, 1, 7),
        tarif_jour=Decimal("0.05"),
        remise_3j_pct=Decimal("10"),
        remise_7j_pct=Decimal("20"),
        forfait_weekend=None,
    )
    assert rounded_total == Decimal("0.14")
    assert details["montant_remise"] == "0.01"
    assert details["prix_total"] == "0.14"
    json.dumps(details)


def test_calculer_tarif_reservation_compare_forfait_weekend() -> None:
    debut = date(2027, 1, 1)
    fin = date(2027, 1, 4)

    weekend_total, weekend_details = calculer_tarif_reservation(
        debut,
        fin,
        Decimal("12.00"),
        remise_3j_pct=None,
        remise_7j_pct=None,
        forfait_weekend=Decimal("25.00"),
    )
    assert weekend_total == Decimal("25.00")
    assert weekend_details["regle_appliquee"] == "forfait_weekend"

    non_cumule_total, non_cumule_details = calculer_tarif_reservation(
        debut,
        fin,
        Decimal("12.00"),
        remise_3j_pct=Decimal("20"),
        remise_7j_pct=Decimal("35"),
        forfait_weekend=Decimal("25.00"),
    )
    assert non_cumule_total == Decimal("25.00")
    assert non_cumule_details["total_tarif_degressif"] == "28.80"

    for forfait in (Decimal("28.80"), Decimal("30.00")):
        standard_total, standard_details = calculer_tarif_reservation(
            debut,
            fin,
            Decimal("12.00"),
            remise_3j_pct=Decimal("20"),
            remise_7j_pct=Decimal("35"),
            forfait_weekend=forfait,
        )
        assert standard_total == Decimal("28.80")
        assert standard_details["regle_appliquee"] == "remise_3j"

    other_period_total, other_period_details = calculer_tarif_reservation(
        date(2027, 1, 7),
        date(2027, 1, 11),
        Decimal("12.00"),
        remise_3j_pct=Decimal("20"),
        remise_7j_pct=Decimal("35"),
        forfait_weekend=Decimal("1.00"),
    )
    assert other_period_total == Decimal("38.40")
    assert other_period_details["forfait_weekend_retenu"] is False


def test_create_reservation(
    client_bob: TestClient,
    bob: User,
    item: dict,
) -> None:
    response = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert isinstance(data["id"], int)
    assert data["item_id"] == item["id"]
    assert data["borrower_id"] == bob.id
    assert data["date_debut"] == "2026-10-10"
    assert data["date_fin"] == "2026-10-12"
    assert data["statut"] == "active"


def test_ac_02_1_estimation_retourne_prix_et_detail_pour_chaque_palier(
    client: TestClient,
    client_alice: TestClient,
    item: dict,
) -> None:
    configured = client_alice.patch(
        f"/items/{item['id']}",
        json={
            "tarif_jour": "10.00",
            "remise_3j_pct": "20",
            "remise_7j_pct": "35",
        },
    )
    assert configured.status_code == 200

    cases = (
        ("2027-01-04", "2027-01-06", "20.00", "tarif_journalier"),
        ("2027-01-04", "2027-01-07", "24.00", "remise_3j"),
        ("2027-01-04", "2027-01-10", "48.00", "remise_3j"),
        ("2027-01-04", "2027-01-11", "45.50", "remise_7j"),
    )
    for date_debut, date_fin, expected_total, expected_rule in cases:
        response = client.get(
            f"/items/{item['id']}/estimation",
            params={"date_debut": date_debut, "date_fin": date_fin},
        )
        assert response.status_code == 200
        assert response.json()["prix_total"] == expected_total
        assert (
            response.json()["detail_tarification"]["regle_appliquee"]
            == expected_rule
        )


def test_ac_02_2_estimation_retient_forfait_weekend_plus_avantageux(
    client: TestClient,
    client_alice: TestClient,
    item: dict,
) -> None:
    configured = client_alice.patch(
        f"/items/{item['id']}",
        json={"tarif_jour": "12.00", "forfait_weekend": "25.00"},
    )
    assert configured.status_code == 200

    response = client.get(
        f"/items/{item['id']}/estimation",
        params={"date_debut": "2027-01-01", "date_fin": "2027-01-04"},
    )

    assert response.status_code == 200
    assert response.json()["prix_total"] == "25.00"
    assert (
        response.json()["detail_tarification"]["regle_appliquee"]
        == "forfait_weekend"
    )


def test_ac_02_3_estimation_refuse_dates_invalides_et_item_absent(
    client: TestClient,
    item: dict,
) -> None:
    invalid_period = client.get(
        f"/items/{item['id']}/estimation",
        params={"date_debut": "2027-01-04", "date_fin": "2027-01-04"},
    )
    missing_item = client.get(
        "/items/999999/estimation",
        params={"date_debut": "2027-01-04", "date_fin": "2027-01-06"},
    )

    assert invalid_period.status_code == 422
    assert missing_item.status_code == 404


def test_ac_03_1_snapshot_prix_et_detail_inchanges_apres_modification_item(
    db_session,
    bob: User,
    item: dict,
) -> None:
    item_model = db_session.get(Item, item["id"])
    assert item_model is not None
    item_model.tarif_jour = Decimal("10.00")
    item_model.remise_3j_pct = Decimal("20")
    item_model.remise_7j_pct = Decimal("35")
    db_session.flush()

    reservation = ReservationService(db_session).create_reservation(
        ReservationCreate(
            item_id=item_model.id,
            date_debut=date(2027, 1, 4),
            date_fin=date(2027, 1, 7),
        ),
        borrower_id=bob.id,
    )
    snapshot_initial = dict(reservation.detail_tarification)
    assert reservation.prix_total_fige == Decimal("24.00")

    item_model.tarif_jour = Decimal("50.00")
    item_model.remise_3j_pct = None
    item_model.remise_7j_pct = None
    db_session.flush()
    db_session.refresh(reservation)

    assert reservation.prix_total_fige == Decimal("24.00")
    assert reservation.detail_tarification == snapshot_initial


def test_reservation_model_accepte_snapshot_historique_null(
    db_session,
    bob: User,
    item: dict,
) -> None:
    reservation = Reservation(
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=date(2027, 1, 10),
        date_fin=date(2027, 1, 12),
        statut="active",
        prix_total_fige=None,
        detail_tarification=None,
    )
    db_session.add(reservation)
    db_session.flush()

    assert reservation.prix_total_fige is None
    assert reservation.detail_tarification is None


def test_create_reservation_verrouille_item_avant_controle_chevauchement(
    db_session,
    bob: User,
    item: dict,
    monkeypatch,
) -> None:
    service = ReservationService(db_session)
    calls = []
    original_lock = service.item_repo.get_for_update
    original_overlap_check = service.repo.has_overlap

    def lock_item(item_id: int):
        calls.append("lock")
        return original_lock(item_id)

    def check_overlap(item_id: int, date_debut: date, date_fin: date) -> bool:
        calls.append("overlap")
        return original_overlap_check(item_id, date_debut, date_fin)

    monkeypatch.setattr(service.item_repo, "get_for_update", lock_item)
    monkeypatch.setattr(service.repo, "has_overlap", check_overlap)

    service.create_reservation(
        ReservationCreate(
            item_id=item["id"],
            date_debut=date(2027, 1, 10),
            date_fin=date(2027, 1, 12),
        ),
        borrower_id=bob.id,
    )

    assert calls == ["lock", "overlap"]


def test_cancel_reservation_locks_item_and_reloads_reservation(
    db_session,
    bob: User,
    item: dict,
    monkeypatch,
) -> None:
    reservation = Reservation(
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=date(2027, 1, 10),
        date_fin=date(2027, 1, 12),
        statut="active",
    )
    db_session.add(reservation)
    db_session.flush()

    service = ReservationService(db_session)
    calls = []
    original_get = service.repo.get
    original_lock = service.item_repo.get_for_update

    def get_reservation(reservation_id: int):
        calls.append("reservation")
        return original_get(reservation_id)

    def lock_item(item_id: int):
        calls.append("item")
        return original_lock(item_id)

    monkeypatch.setattr(service.repo, "get", get_reservation)
    monkeypatch.setattr(service.item_repo, "get_for_update", lock_item)

    service.cancel_reservation(reservation.id, user_id=bob.id)

    assert calls == ["reservation", "item", "reservation"]


def test_complete_reservation_locks_item_and_reloads_reservation(
    db_session,
    alice: User,
    bob: User,
    item: dict,
    monkeypatch,
) -> None:
    reservation = Reservation(
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=date(2027, 1, 10),
        date_fin=date(2027, 1, 12),
        statut="active",
    )
    db_session.add(reservation)
    db_session.flush()

    service = ReservationService(db_session)
    calls = []
    original_get = service.repo.get
    original_lock = service.item_repo.get_for_update

    def get_reservation(reservation_id: int):
        calls.append("reservation")
        return original_get(reservation_id)

    def lock_item(item_id: int):
        calls.append("item")
        return original_lock(item_id)

    monkeypatch.setattr(service.repo, "get", get_reservation)
    monkeypatch.setattr(service.item_repo, "get_for_update", lock_item)

    with pytest.raises(ConflictError):
            service.complete_reservation(reservation.id, user_id=alice.id)
        
    assert calls == ["reservation", "item", "reservation"]

    
        
def test_create_reservation_invalid_dates(
    client_bob: TestClient,
    item: dict,
) -> None:
    response = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-12",
            "date_fin": "2026-10-10",
        },
    )

    assert response.status_code == 422


def test_list_reservations(
    client_bob: TestClient,
    item: dict,
) -> None:
    r1 = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )
    assert r1.status_code == 201

    r2 = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-15",
            "date_fin": "2026-10-17",
        },
    )
    assert r2.status_code == 201

    response = client_bob.get("/reservations")

    assert response.status_code == 200

    data = [r for r in response.json() if r["item_id"] == item["id"]]

    assert len(data) == 2
    assert data[0]["id"] == r1.json()["id"]
    assert data[1]["id"] == r2.json()["id"]
    assert data[0]["statut"] == "active"
    assert data[1]["statut"] == "active"


def test_list_reservations_by_item(
    client_bob: TestClient,
    item: dict,
) -> None:
    response = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )
    assert response.status_code == 201

    response = client_bob.get(f"/reservations?item_id={item['id']}")

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["item_id"] == item["id"]


def test_get_reservation(
    client_bob: TestClient,
    item: dict,
) -> None:
    response = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )

    assert response.status_code == 201

    reservation_id = response.json()["id"]

    response = client_bob.get(f"/reservations/{reservation_id}")

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == reservation_id
    assert data["item_id"] == item["id"]
    assert data["statut"] == "active"


def test_get_reservation_not_found(client_bob: TestClient) -> None:
    response = client_bob.get("/reservations/999999")

    assert response.status_code == 404


def test_cancel_reservation(
    client_bob: TestClient,
    item: dict,
) -> None:
    response = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )

    assert response.status_code == 201

    reservation_id = response.json()["id"]

    response = client_bob.post(f"/reservations/{reservation_id}/annuler")

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == reservation_id
    assert data["statut"] == "annulee"


def test_cancel_reservation_twice(
    client_bob: TestClient,
    item: dict,
) -> None:
    response = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )

    assert response.status_code == 201

    reservation_id = response.json()["id"]

    response = client_bob.post(f"/reservations/{reservation_id}/annuler")
    assert response.status_code == 200

    response = client_bob.post(f"/reservations/{reservation_id}/annuler")

    assert response.status_code == 409


def test_cancel_reservation_not_found(client_bob: TestClient) -> None:
    response = client_bob.post("/reservations/999999/annuler")

    assert response.status_code == 404


def test_create_reservation_self_booking_forbidden(
    client_alice: TestClient,
    item: dict,
) -> None:
    response = client_alice.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )

    assert response.status_code == 403


def test_create_reservation_overlap_conflict(
    client_bob: TestClient,
    item: dict,
) -> None:
    first = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-15",
        },
    )
    assert first.status_code == 201

    overlap = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-12",
            "date_fin": "2026-10-18",
        },
    )

    assert overlap.status_code == 409


def test_patch_cancel_reservation(
    client_bob: TestClient,
    item: dict,
) -> None:
    created = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )
    assert created.status_code == 201
    reservation_id = created.json()["id"]

    # 1ère annulation via PATCH -> 200 OK
    resp_ok = client_bob.patch(
        f"/reservations/{reservation_id}",
        json={"statut": "annulee"},
    )
    assert resp_ok.status_code == 200
    assert resp_ok.json()["statut"] == "annulee"

    # 2e annulation via PATCH -> 409 Conflict
    resp_conflict = client_bob.patch(
        f"/reservations/{reservation_id}",
        json={"statut": "annulee"},
    )
    assert resp_conflict.status_code == 409

    # Réservation inexistante -> 404 Not Found
    resp_not_found = client_bob.patch(
        "/reservations/999999",
        json={"statut": "annulee"},
    )
    assert resp_not_found.status_code == 404


def test_ac_01_1_refuser_cloture_unilaterale_sans_code_pin(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    created = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )
    assert created.status_code == 201
    reservation_id = created.json()["id"]
    etats = client_bob.get(
        f"/reservations/{reservation_id}/etats-des-lieux"
    )
    assert etats.status_code == 200
    assert etats.json() == {"depart": None, "retour": None}

    response = client_alice.post(
        f"/reservations/{reservation_id}/terminer"
    )

    assert response.status_code == 409
    assert client_bob.get(
        f"/reservations/{created.json()['id']}"
    ).json()["statut"] == "active"


def test_ac_01_2_cloturer_reservation_inexistante(
    client_alice: TestClient,
) -> None:
    response = client_alice.post("/reservations/999999/terminer")

    assert response.status_code == 404


def test_ac_01_3_cloturer_reservation_interdite_autre_proprietaire(
    client_bob: TestClient,
    item: dict,
) -> None:
    created = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )
    assert created.status_code == 201

    response = client_bob.post(
        f"/reservations/{created.json()['id']}/terminer"
    )

    assert response.status_code == 403
    assert client_bob.get(
        f"/reservations/{created.json()['id']}"
    ).json()["statut"] == "active"


def test_ac_01_4_cloturer_reservation_sans_authentification(
    client: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    created = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )
    assert created.status_code == 201

    response = client.post(
        f"/reservations/{created.json()['id']}/terminer"
    )

    assert response.status_code == 401


def test_ac_01_5_refuser_cloture_reservation_annulee_ou_terminee(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    cancelled = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )
    assert cancelled.status_code == 201
    cancelled_id = cancelled.json()["id"]
    assert client_bob.post(
        f"/reservations/{cancelled_id}/annuler"
    ).status_code == 200

    response = client_alice.post(
        f"/reservations/{cancelled_id}/terminer"
    )

    assert response.status_code == 409
    assert client_bob.get(f"/reservations/{cancelled_id}").json()["statut"] == "annulee"

    active = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-15",
            "date_fin": "2026-10-17",
        },
    )
    assert active.status_code == 201
    active_id = active.json()["id"]

    response = client_alice.post(
        f"/reservations/{active_id}/terminer"
    )

    assert response.status_code == 409
    assert client_bob.get(f"/reservations/{active_id}").json()["statut"] == "active"
    assert client_alice.patch(
        f"/reservations/{active_id}",
        json={"statut": "terminee"},
    ).status_code == 422