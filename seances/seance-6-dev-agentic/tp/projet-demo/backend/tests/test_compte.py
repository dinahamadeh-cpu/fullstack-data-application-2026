import csv
import io
from datetime import date, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import Session

from app.models.item import Item
from app.models.reservation import Reservation
from app.models.user import User
from app.services.compte import CompteService


def _create_reservation(
    db_session: Session,
    *,
    item_id: int,
    borrower_id: int,
    date_debut: date,
    date_fin: date,
    statut: str,
    prix_total_fige: Decimal | None,
) -> Reservation:
    reservation = Reservation(
        item_id=item_id,
        borrower_id=borrower_id,
        date_debut=date_debut,
        date_fin=date_fin,
        statut=statut,
        prix_total_fige=prix_total_fige,
    )
    db_session.add(reservation)
    db_session.flush()
    return reservation


def _create_owned_by_bob_item(db_session: Session, bob: User) -> Item:
    item = Item(
        owner_id=bob.id,
        titre="Objet de Bob",
        tarif_jour=Decimal("10.00"),
    )
    db_session.add(item)
    db_session.flush()
    return item


def _read_csv_response(response) -> list[list[str]]:
    return list(
        csv.reader(
            io.StringIO(response.content.decode("utf-8"), newline="")
        )
    )


def test_ac_01_1_dashboard_retourne_les_trois_vues(
    db_session: Session,
    client_alice: TestClient,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    bob_item = _create_owned_by_bob_item(db_session, bob)
    today = date.today()
    _create_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=today - timedelta(days=10),
        date_fin=today - timedelta(days=8),
        statut="terminee",
        prix_total_fige=Decimal("45.50"),
    )
    emprunt_alice = _create_reservation(
        db_session,
        item_id=bob_item.id,
        borrower_id=alice.id,
        date_debut=today - timedelta(days=7),
        date_fin=today - timedelta(days=5),
        statut="terminee",
        prix_total_fige=Decimal("12.25"),
    )

    response = client_alice.get("/compte/tableau-de-bord")

    assert response.status_code == 200
    data = response.json()
    assert set(data) == {
        "objets_pretes",
        "emprunts_actifs",
        "emprunts_passes",
        "emprunts_annules",
        "bilan",
    }
    assert [objet["id"] for objet in data["objets_pretes"]] == [item["id"]]
    assert [emprunt["id"] for emprunt in data["emprunts_passes"]] == [
        emprunt_alice.id
    ]
    assert Decimal(data["bilan"]["revenus"]) == Decimal("45.50")
    assert Decimal(data["bilan"]["depenses"]) == Decimal("12.25")


def test_ac_01_2_dashboard_refuse_utilisateur_non_authentifie(
    client: TestClient,
) -> None:
    response = client.get("/compte/tableau-de-bord")

    assert response.status_code == 401


def test_ac_01_3_dashboard_ignore_une_demande_de_donnees_tierces(
    db_session: Session,
    client_alice: TestClient,
    bob: User,
    item: dict,
) -> None:
    bob_item = _create_owned_by_bob_item(db_session, bob)
    today = date.today()
    _create_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=today - timedelta(days=4),
        date_fin=today - timedelta(days=2),
        statut="terminee",
        prix_total_fige=Decimal("30.00"),
    )

    response = client_alice.get(
        "/compte/tableau-de-bord",
        params={"user_id": bob.id},
    )

    assert response.status_code == 200
    data = response.json()
    assert [objet["id"] for objet in data["objets_pretes"]] == [item["id"]]
    assert bob_item.id not in {
        objet["id"] for objet in data["objets_pretes"]
    }
    assert data["emprunts_actifs"] == []
    assert data["emprunts_passes"] == []
    assert data["emprunts_annules"] == []
    assert Decimal(data["bilan"]["revenus"]) == Decimal("30.00")


def test_ac_01_4_dashboard_vide_retourne_listes_vides_et_totaux_zero(
    client_admin: TestClient,
) -> None:
    response = client_admin.get("/compte/tableau-de-bord")

    assert response.status_code == 200
    data = response.json()
    assert data["objets_pretes"] == []
    assert data["emprunts_actifs"] == []
    assert data["emprunts_passes"] == []
    assert data["emprunts_annules"] == []
    assert Decimal(data["bilan"]["revenus"]) == Decimal("0.00")
    assert Decimal(data["bilan"]["depenses"]) == Decimal("0.00")
    assert data["bilan"]["incomplet"] is False


def test_ac_02_4_dashboard_ne_retourne_pas_les_objets_d_autrui(
    db_session: Session,
    client_alice: TestClient,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    bob_item = _create_owned_by_bob_item(db_session, bob)
    today = date.today()
    _create_reservation(
        db_session,
        item_id=bob_item.id,
        borrower_id=alice.id,
        date_debut=today - timedelta(days=4),
        date_fin=today - timedelta(days=1),
        statut="terminee",
        prix_total_fige=Decimal("30.00"),
    )

    response = client_alice.get("/compte/tableau-de-bord")

    assert response.status_code == 200
    data = response.json()
    assert [objet["id"] for objet in data["objets_pretes"]] == [item["id"]]
    assert data["objets_pretes"][0]["taux_occupation"] == "0"


def test_ac_03_1_emprunts_classes_et_litiges_badges(
    db_session: Session,
    client_alice: TestClient,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    bob_item = _create_owned_by_bob_item(db_session, bob)
    today = date.today()
    reservations = {
        statut: _create_reservation(
            db_session,
            item_id=bob_item.id,
            borrower_id=alice.id,
            date_debut=today - timedelta(days=offset + 2),
            date_fin=today - timedelta(days=offset + 1),
            statut=statut,
            prix_total_fige=Decimal("10.00"),
        )
        for statut, offset in (
            ("active", 0),
            ("terminee", 2),
            ("annulee", 4),
            ("litige", 6),
        )
    }
    _create_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=today - timedelta(days=10),
        date_fin=today - timedelta(days=9),
        statut="active",
        prix_total_fige=Decimal("10.00"),
    )

    response = client_alice.get("/compte/tableau-de-bord")

    assert response.status_code == 200
    data = response.json()
    assert {
        row["id"] for row in data["emprunts_actifs"]
    } == {
        reservations["active"].id,
        reservations["litige"].id,
    }
    assert {
        row["statut"] for row in data["emprunts_actifs"]
    } == {"active", "litige"}
    assert [row["id"] for row in data["emprunts_passes"]] == [
        reservations["terminee"].id
    ]
    assert [row["id"] for row in data["emprunts_annules"]] == [
        reservations["annulee"].id
    ]


def test_ac_03_2_emprunts_vides(
    client_admin: TestClient,
) -> None:
    response = client_admin.get("/compte/tableau-de-bord")

    assert response.status_code == 200
    assert response.json()["emprunts_actifs"] == []
    assert response.json()["emprunts_passes"] == []
    assert response.json()["emprunts_annules"] == []


def test_ac_03_3_emprunts_isoles_par_emprunteur(
    db_session: Session,
    client_alice: TestClient,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    bob_item = _create_owned_by_bob_item(db_session, bob)
    today = date.today()
    emprunt_alice = _create_reservation(
        db_session,
        item_id=bob_item.id,
        borrower_id=alice.id,
        date_debut=today - timedelta(days=4),
        date_fin=today - timedelta(days=2),
        statut="active",
        prix_total_fige=Decimal("20.00"),
    )
    _create_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=today - timedelta(days=1),
        date_fin=today,
        statut="active",
        prix_total_fige=Decimal("10.00"),
    )

    response = client_alice.get("/compte/tableau-de-bord")

    assert response.status_code == 200
    data = response.json()
    assert [row["id"] for row in data["emprunts_actifs"]] == [
        emprunt_alice.id
    ]
    assert data["emprunts_actifs"][0]["item_titre"] == bob_item.titre


def test_ac_04_3_bilan_vide_retourne_zero(
    client_admin: TestClient,
) -> None:
    response = client_admin.get("/compte/tableau-de-bord")

    assert response.status_code == 200
    assert Decimal(response.json()["bilan"]["revenus"]) == Decimal("0.00")
    assert Decimal(response.json()["bilan"]["depenses"]) == Decimal("0.00")


def test_ac_04_5_bilan_isole_par_compte_et_admin(
    db_session: Session,
    client_admin: TestClient,
    alice: User,
    bob: User,
    admin: User,
    item: dict,
) -> None:
    bob_item = _create_owned_by_bob_item(db_session, bob)
    admin_item = Item(
        owner_id=admin.id,
        titre="Objet admin",
        tarif_jour=Decimal("10.00"),
    )
    db_session.add(admin_item)
    db_session.flush()
    today = date.today()
    _create_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=today - timedelta(days=10),
        date_fin=today - timedelta(days=8),
        statut="terminee",
        prix_total_fige=Decimal("45.50"),
    )
    _create_reservation(
        db_session,
        item_id=bob_item.id,
        borrower_id=alice.id,
        date_debut=today - timedelta(days=7),
        date_fin=today - timedelta(days=5),
        statut="terminee",
        prix_total_fige=Decimal("12.25"),
    )
    _create_reservation(
        db_session,
        item_id=admin_item.id,
        borrower_id=bob.id,
        date_debut=today - timedelta(days=4),
        date_fin=today - timedelta(days=2),
        statut="terminee",
        prix_total_fige=Decimal("30.00"),
    )
    admin_expense_item = _create_owned_by_bob_item(db_session, bob)
    _create_reservation(
        db_session,
        item_id=admin_expense_item.id,
        borrower_id=admin.id,
        date_debut=today - timedelta(days=1),
        date_fin=today,
        statut="terminee",
        prix_total_fige=Decimal("7.00"),
    )

    response = client_admin.get("/compte/tableau-de-bord")

    assert response.status_code == 200
    data = response.json()
    assert Decimal(data["bilan"]["revenus"]) == Decimal("30.00")
    assert Decimal(data["bilan"]["depenses"]) == Decimal("7.00")


def test_ac_01_3_historique_csv_isole_par_compte(
    db_session: Session,
    client_alice: TestClient,
    alice: User,
    bob: User,
    admin: User,
    item: dict,
) -> None:
    admin_item = Item(
        owner_id=admin.id,
        titre="Objet admin",
        tarif_jour=Decimal("10.00"),
    )
    db_session.add(admin_item)
    db_session.flush()
    today = date.today()
    alice_reservation = _create_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=today - timedelta(days=4),
        date_fin=today - timedelta(days=2),
        statut="terminee",
        prix_total_fige=Decimal("30.00"),
    )
    third_party_reservation = _create_reservation(
        db_session,
        item_id=admin_item.id,
        borrower_id=bob.id,
        date_debut=today - timedelta(days=1),
        date_fin=today,
        statut="active",
        prix_total_fige=Decimal("10.00"),
    )

    response = client_alice.get(
        "/compte/historique.csv",
        params={"user_id": bob.id},
    )

    assert response.status_code == 200
    rows = _read_csv_response(response)
    assert [row[0] for row in rows[1:]] == [str(alice_reservation.id)]
    assert third_party_reservation.id not in {
        int(row[0]) for row in rows[1:]
    }


def test_ac_05_1_csv_inclut_roles_et_une_ligne_par_reservation(
    db_session: Session,
    client_alice: TestClient,
    alice: User,
    bob: User,
    admin: User,
    item: dict,
) -> None:
    bob_item = _create_owned_by_bob_item(db_session, bob)
    admin_item = Item(
        owner_id=admin.id,
        titre="Objet hors historique",
        tarif_jour=Decimal("10.00"),
    )
    db_session.add(admin_item)
    db_session.flush()
    today = date.today()
    own_reservations = []
    for offset, statut in enumerate(
        ("active", "terminee", "annulee", "litige")
    ):
        own_reservations.append(
            _create_reservation(
                db_session,
                item_id=item["id"],
                borrower_id=bob.id,
                date_debut=today - timedelta(days=offset + 8),
                date_fin=today - timedelta(days=offset + 7),
                statut=statut,
                prix_total_fige=(
                    None if statut == "terminee" else Decimal("10.00")
                ),
            )
        )
    borrower_reservation = _create_reservation(
        db_session,
        item_id=bob_item.id,
        borrower_id=alice.id,
        date_debut=today - timedelta(days=3),
        date_fin=today - timedelta(days=2),
        statut="terminee",
        prix_total_fige=Decimal("12.25"),
    )
    unrelated_reservation = _create_reservation(
        db_session,
        item_id=admin_item.id,
        borrower_id=bob.id,
        date_debut=today - timedelta(days=1),
        date_fin=today,
        statut="active",
        prix_total_fige=Decimal("10.00"),
    )

    response = client_alice.get("/compte/historique.csv")

    assert response.status_code == 200
    rows = _read_csv_response(response)
    assert rows[0] == [
        "reservation_id",
        "role",
        "objet",
        "date_debut",
        "date_fin",
        "statut",
        "prix_total_fige",
    ]
    assert len(rows) == len(own_reservations) + 2
    rows_by_id = {int(row[0]): row for row in rows[1:]}
    for reservation in own_reservations:
        assert rows_by_id[reservation.id][1] == "preteur"
        assert rows_by_id[reservation.id][5] == reservation.statut
    assert rows_by_id[own_reservations[1].id][6] == ""
    assert rows_by_id[borrower_reservation.id][1] == "emprunteur"
    assert unrelated_reservation.id not in rows_by_id


def test_ac_05_2_csv_vide_contient_uniquement_entetes(
    client_admin: TestClient,
) -> None:
    response = client_admin.get("/compte/historique.csv")

    assert response.status_code == 200
    assert _read_csv_response(response) == [
        [
            "reservation_id",
            "role",
            "objet",
            "date_debut",
            "date_fin",
            "statut",
            "prix_total_fige",
        ]
    ]


@pytest.mark.parametrize(
    "prefix",
    ("=", "+", "-", "@", "\t", "\r"),
)
def test_ac_05_3_csv_neutralise_les_prefixes_de_formule(
    db_session: Session,
    client_alice: TestClient,
    alice: User,
    bob: User,
    item: dict,
    prefix: str,
) -> None:
    item_model = db_session.get(Item, item["id"])
    assert item_model is not None
    item_model.titre = f"{prefix}SUM(1+1)"
    db_session.flush()
    today = date.today()
    _create_reservation(
        db_session,
        item_id=item_model.id,
        borrower_id=bob.id,
        date_debut=today - timedelta(days=2),
        date_fin=today - timedelta(days=1),
        statut="active",
        prix_total_fige=Decimal("10.00"),
    )

    response = client_alice.get("/compte/historique.csv")

    assert response.status_code == 200
    rows = _read_csv_response(response)
    assert rows[1][2] == f"'{prefix}SUM(1+1)"


def test_ac_05_4_export_refuse_visiteur_et_ne_permet_pas_export_tiers(
    db_session: Session,
    client: TestClient,
    client_alice: TestClient,
    bob: User,
    item: dict,
) -> None:
    today = date.today()
    own_reservation = _create_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=today - timedelta(days=2),
        date_fin=today - timedelta(days=1),
        statut="active",
        prix_total_fige=Decimal("10.00"),
    )

    anonymous_response = client.get("/compte/historique.csv")
    third_party_response = client_alice.get(
        "/compte/historique.csv",
        params={"user_id": bob.id},
    )

    assert anonymous_response.status_code == 401
    assert third_party_response.status_code == 200
    rows = _read_csv_response(third_party_response)
    assert [row[0] for row in rows[1:]] == [str(own_reservation.id)]


def test_export_csv_retourne_type_et_nom_de_fichier_attendus(
    client_admin: TestClient,
) -> None:
    response = client_admin.get("/compte/historique.csv")

    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    assert (
        response.headers["content-disposition"]
        == 'attachment; filename="historique-reservations.csv"'
    )
    assert response.headers["cache-control"] == "no-store"
def test_ac_02_1_taux_occupation_sur_trente_jours(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    today = date.today()
    _create_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=today - timedelta(days=12),
        date_fin=today - timedelta(days=8),
        statut="terminee",
        prix_total_fige=Decimal("40.00"),
    )
    _create_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=today - timedelta(days=3),
        date_fin=today - timedelta(days=1),
        statut="active",
        prix_total_fige=Decimal("20.00"),
    )

    dashboard = CompteService(db_session).get_dashboard(alice.id)

    assert len(dashboard.objets_pretes) == 1
    assert dashboard.objets_pretes[0].taux_occupation == Decimal("20")


def test_ac_02_2_reservations_annulees_exclues_occupation(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    today = date.today()
    _create_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=today - timedelta(days=4),
        date_fin=today - timedelta(days=1),
        statut="annulee",
        prix_total_fige=Decimal("30.00"),
    )

    dashboard = CompteService(db_session).get_dashboard(alice.id)

    assert [objet.id for objet in dashboard.objets_pretes] == [item["id"]]
    assert dashboard.objets_pretes[0].taux_occupation == Decimal("0")


def test_occupation_chevauchements_comptes_une_seule_fois(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    today = date.today()
    for date_debut, date_fin in (
        (today - timedelta(days=5), today - timedelta(days=1)),
        (today - timedelta(days=3), today),
    ):
        _create_reservation(
            db_session,
            item_id=item["id"],
            borrower_id=bob.id,
            date_debut=date_debut,
            date_fin=date_fin,
            statut="active",
            prix_total_fige=Decimal("10.00"),
        )

    dashboard = CompteService(db_session).get_dashboard(alice.id)

    taux = dashboard.objets_pretes[0].taux_occupation
    assert taux > Decimal("16")
    assert taux < Decimal("17")


def test_ac_02_3_occupation_nulle_sans_division_par_zero(
    db_session: Session,
    alice: User,
    item: dict,
) -> None:
    dashboard = CompteService(db_session).get_dashboard(alice.id)

    assert [objet.id for objet in dashboard.objets_pretes] == [item["id"]]
    assert dashboard.objets_pretes[0].taux_occupation == Decimal("0")


def test_ac_02_4_objets_et_occupation_isoles_par_proprietaire(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    bob_item = _create_owned_by_bob_item(db_session, bob)
    today = date.today()
    _create_reservation(
        db_session,
        item_id=bob_item.id,
        borrower_id=alice.id,
        date_debut=today - timedelta(days=4),
        date_fin=today - timedelta(days=1),
        statut="terminee",
        prix_total_fige=Decimal("30.00"),
    )

    dashboard = CompteService(db_session).get_dashboard(alice.id)

    assert [objet.id for objet in dashboard.objets_pretes] == [item["id"]]
    assert dashboard.objets_pretes[0].taux_occupation == Decimal("0")


def test_ac_04_1_sommes_separees_par_role(
    db_session: Session,
    alice: User,
    bob: User,
    admin: User,
    item: dict,
) -> None:
    bob_item = _create_owned_by_bob_item(db_session, bob)
    admin_item = Item(
        owner_id=admin.id,
        titre="Objet de l'admin",
        tarif_jour=Decimal("10.00"),
    )
    db_session.add(admin_item)
    db_session.flush()
    today = date.today()
    _create_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=today - timedelta(days=10),
        date_fin=today - timedelta(days=8),
        statut="terminee",
        prix_total_fige=Decimal("45.50"),
    )
    _create_reservation(
        db_session,
        item_id=bob_item.id,
        borrower_id=alice.id,
        date_debut=today - timedelta(days=7),
        date_fin=today - timedelta(days=5),
        statut="terminee",
        prix_total_fige=Decimal("12.25"),
    )
    _create_reservation(
        db_session,
        item_id=admin_item.id,
        borrower_id=bob.id,
        date_debut=today - timedelta(days=4),
        date_fin=today - timedelta(days=2),
        statut="terminee",
        prix_total_fige=Decimal("1000.00"),
    )

    dashboard = CompteService(db_session).get_dashboard(alice.id)

    assert dashboard.bilan.revenus == Decimal("45.50")
    assert dashboard.bilan.depenses == Decimal("12.25")
    assert dashboard.bilan.incomplet is False


def test_ac_04_2_etats_non_termines_exclus_du_bilan(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    bob_item = _create_owned_by_bob_item(db_session, bob)
    today = date.today()
    dates = (
        (today - timedelta(days=12), today - timedelta(days=11)),
        (today - timedelta(days=10), today - timedelta(days=9)),
        (today - timedelta(days=8), today - timedelta(days=7)),
    )
    for statut, (date_debut, date_fin) in zip(
        ("active", "annulee", "litige"),
        dates,
        strict=True,
    ):
        _create_reservation(
            db_session,
            item_id=item["id"],
            borrower_id=bob.id,
            date_debut=date_debut,
            date_fin=date_fin,
            statut=statut,
            prix_total_fige=Decimal("100.00"),
        )
        _create_reservation(
            db_session,
            item_id=bob_item.id,
            borrower_id=alice.id,
            date_debut=date_debut,
            date_fin=date_fin,
            statut=statut,
            prix_total_fige=Decimal("100.00"),
        )

    dashboard = CompteService(db_session).get_dashboard(alice.id)

    assert dashboard.bilan.revenus == Decimal("0.00")
    assert dashboard.bilan.depenses == Decimal("0.00")


def test_ac_04_4_montants_absents_signalent_bilan_incomplet(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    today = date.today()
    _create_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=today - timedelta(days=4),
        date_fin=today - timedelta(days=2),
        statut="terminee",
        prix_total_fige=None,
    )

    dashboard = CompteService(db_session).get_dashboard(alice.id)

    assert dashboard.bilan.revenus == Decimal("0.00")
    assert dashboard.bilan.incomplet is True


def test_emprunts_sont_classes_et_litiges_regroupes_avec_les_actifs(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    today = date.today()
    reservations = {
        statut: _create_reservation(
            db_session,
            item_id=item["id"],
            borrower_id=bob.id,
            date_debut=today - timedelta(days=offset + 2),
            date_fin=today - timedelta(days=offset + 1),
            statut=statut,
            prix_total_fige=Decimal("10.00"),
        )
        for statut, offset in (
            ("active", 0),
            ("terminee", 2),
            ("annulee", 4),
            ("litige", 6),
        )
    }

    dashboard = CompteService(db_session).get_dashboard(bob.id)

    assert {row.id for row in dashboard.emprunts_actifs} == {
        reservations["active"].id,
        reservations["litige"].id,
    }
    assert {row.id for row in dashboard.emprunts_passes} == {
        reservations["terminee"].id,
    }
    assert {row.id for row in dashboard.emprunts_annules} == {
        reservations["annulee"].id,
    }
