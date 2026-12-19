from importlib.util import module_from_spec, spec_from_file_location
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.item import Item
from app.models.tag import Tag, item_tags
from app.models.user import User

MIGRATION_PATH = (
    Path(__file__).parents[1]
    / "alembic"
    / "versions"
    / "ab17e4c92d60_add_categories_and_tags.py"
)


def test_item_without_category_keeps_existing_shape(
    db_session: Session,
    alice: User,
) -> None:
    item = Item(
        owner_id=alice.id,
        titre="Objet existant",
        tarif_jour=Decimal("12.00"),
    )
    db_session.add(item)
    db_session.flush()

    assert item.categorie_id is None
    assert item.categorie is None
    assert item.tags == []


def test_migration_categories_tags_preserves_items_and_seeds_categories(
    db_session: Session,
) -> None:
    connection = db_session.connection()
    schema_name = f"catalog_migration_{uuid4().hex}"
    connection.execute(text(f'CREATE SCHEMA "{schema_name}"'))
    connection.execute(text(f'SET LOCAL search_path TO "{schema_name}"'))
    connection.execute(
        text(
            "CREATE TABLE users ("
            "id INTEGER PRIMARY KEY, "
            "role VARCHAR(20) NOT NULL DEFAULT 'member'"
            ")"
        )
    )
    connection.execute(
        text(
            "CREATE TABLE items ("
            "id INTEGER PRIMARY KEY, "
            "owner_id INTEGER NOT NULL REFERENCES users(id), "
            "titre VARCHAR(120) NOT NULL"
            ")"
        )
    )
    connection.execute(text("INSERT INTO users (id) VALUES (1)"))
    connection.execute(
        text("INSERT INTO items (id, owner_id, titre) VALUES (1, 1, 'Perceuse')")
    )

    spec = spec_from_file_location("catalog_migration", MIGRATION_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Impossible de charger la migration {MIGRATION_PATH}")
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)

    with Operations.context(MigrationContext.configure(connection)):
        migration.upgrade()

    preserved_item = connection.execute(
        text("SELECT id, titre, categorie_id FROM items WHERE id = 1")
    ).one()
    assert preserved_item == (1, "Perceuse", None)
    category_names = set(
        connection.execute(
            text("SELECT nom FROM categories")
        ).scalars()
    )
    assert category_names == {
        "Bricolage",
        "Audiovisuel",
        "Camping",
        "Électronique",
    }

    with Operations.context(MigrationContext.configure(connection)):
        migration.downgrade()

    preserved_item_after_downgrade = connection.execute(
        text("SELECT id, titre FROM items WHERE id = 1")
    ).one()
    assert preserved_item_after_downgrade == (1, "Perceuse")
    connection.execute(text("SET LOCAL search_path TO public"))
    connection.execute(text(f'DROP SCHEMA "{schema_name}" CASCADE'))


def test_item_can_be_associated_with_category_and_tags(
    db_session: Session,
    alice: User,
) -> None:
    category = Category(nom="Bricolage", nom_normalise="bricolage")
    tag = Tag(nom="batterie")
    item = Item(
        owner_id=alice.id,
        titre="Perceuse",
        tarif_jour=Decimal("12.00"),
        categorie=category,
        tags=[tag],
    )
    db_session.add(item)
    db_session.flush()
    db_session.expire_all()

    saved_item = db_session.get(Item, item.id)

    assert saved_item is not None
    assert saved_item.categorie is not None
    assert saved_item.categorie.nom == "Bricolage"
    assert [saved_tag.nom for saved_tag in saved_item.tags] == ["batterie"]


def test_category_must_have_a_normalized_unique_name(
    db_session: Session,
) -> None:
    db_session.add(Category(nom="Bricolage", nom_normalise="bricolage"))
    db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                Category(
                    nom="Bricolage",
                    nom_normalise="bricolage",
                )
            )
            db_session.flush()


def test_tag_association_is_unique_per_item(
    db_session: Session,
    alice: User,
) -> None:
    tag = Tag(nom="batterie")
    item = Item(
        owner_id=alice.id,
        titre="Perceuse",
        tarif_jour=Decimal("12.00"),
        tags=[tag],
    )
    db_session.add(item)
    db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.execute(
                item_tags.insert().values(item_id=item.id, tag_id=tag.id)
            )


def test_deleting_category_detaches_item(
    db_session: Session,
    alice: User,
) -> None:
    category = Category(nom="Bricolage", nom_normalise="bricolage")
    item = Item(
        owner_id=alice.id,
        titre="Perceuse",
        tarif_jour=Decimal("12.00"),
        categorie=category,
    )
    db_session.add(item)
    db_session.flush()
    item_id = item.id

    db_session.delete(category)
    db_session.flush()
    db_session.refresh(item)

    assert db_session.get(Item, item_id) is item
    assert item.categorie_id is None
    assert item.categorie is None
