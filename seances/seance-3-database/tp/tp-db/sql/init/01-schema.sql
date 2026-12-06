-- Table des utilisateurs
CREATE TABLE users (
    id              BIGSERIAL PRIMARY KEY,
    email           VARCHAR(255) NOT NULL UNIQUE,
    password_hash   TEXT         NOT NULL,
    display_name    VARCHAR(80)  NOT NULL,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- Table des objets mis en location
CREATE TABLE items (
    id              BIGSERIAL PRIMARY KEY,
    owner_id        INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    titre           VARCHAR(120) NOT NULL,
    description     TEXT,
    tarif_jour      NUMERIC NOT NULL CHECK (tarif_jour > 0),
    disponible      BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Table des réservations
CREATE TABLE reservations (
    id              BIGSERIAL PRIMARY KEY,
    item_id         INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    borrower_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    date_debut      DATE NOT NULL,
    date_fin        DATE NOT NULL,
    statut          VARCHAR(10) NOT NULL DEFAULT 'active'
                        CHECK (statut IN ('active', 'annulee', 'terminee')),
    CONSTRAINT chk_dates CHECK (date_fin > date_debut)
);
