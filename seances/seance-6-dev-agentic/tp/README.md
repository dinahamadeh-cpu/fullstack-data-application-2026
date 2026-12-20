# GearShare

Application web full-stack de location et partage d'objets entre particuliers, construite avec **FastAPI**, **PostgreSQL**, **SQLAlchemy / Alembic** et un frontend **Jinja2**, entièrement conteneurisée avec **Docker Compose**.

## Prérequis

- [Git](https://git-scm.com/)
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (lancé avant d'exécuter les commandes)

---

## Documentation & Processus agentic

- **Journal de prompts & retours critiques** : [`docs/PROMPT_LOG.md`](./docs/PROMPT_LOG.md)  — détaille notre workflow incrémental, des exemples de prompts d'itération, la résolution de conflits Git/Alembic et notre retour d'expérience honnête sur l'usage de l'agent.
- **Spécifications, plans & revues** : dossier `docs/features/` (fiches `fiche.md`, plans d'implémentation `plan.md` et documents de revue `review.md`).

## Lancement rapide (sur n'importe quel PC)

### 1. Cloner le dépôt et se placer dans le dossier du projet

```bash
git clone https://github.com/dinahamadeh-cpu/fullstack-data-application-2026.git
cd fullstack-data-application-2026/seances/seance-6-dev-agentic/tp/projet-demo
```

### 2. Configurer le fichier d'environnement `.env`

Si le fichier `.env` n'est pas présent à la racine de `projet-demo`, créez-le à partir de `.env.example` (ou avec les variables attendues par `docker-compose.yml`) :

```bash
# Linux / macOS / Git Bash
cp .env.example .env

# Windows (PowerShell)
Copy-Item .env.example .env
```

> **Variables utilisées par `db` et `backend`** : `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, ainsi que l'URL de base de données et la clé secrète JWT définies dans `.env.example`.

### 3. Construire et démarrer les conteneurs

```bash
docker compose up -d --build
```

Vérifier que les 3 services (`db`, `backend`, `frontend`) sont bien lancés :

```bash
docker compose ps
```

### 4. Appliquer les migrations de base de données

```bash
docker compose run --rm backend alembic upgrade head
```

### 5. Accéder à l'application

- **Interface web (Frontend)** : http://localhost:8081
- **Documentation interactive API (Swagger)** : http://localhost:8000/docs

---

## Créer un compte administrateur (optionnel)

Par défaut, tout compte inscrit via l'interface web possède le rôle `member`. Pour tester les fonctionnalités d'administration (gestion des catégories, modération sur `/admin/signalements`) :

1. Inscrivez d'abord un compte sur http://localhost:8081 (ex. `admin@example.com`).
2. Ouvrez `psql` dans le conteneur `db` :
   ```bash
   docker compose exec db sh -c 'psql -U $POSTGRES_USER -d $POSTGRES_DB'
   ```
3. Passez le compte en `admin`, puis quittez avec `\q` :
   ```sql
   UPDATE users SET role = 'admin' WHERE email = 'admin@example.com';
   \q
   ```
4. Déconnectez-vous puis reconnectez-vous sur http://localhost:8081 (et dans Swagger) pour rafraîchir le token.

---

## Lancer les tests

### Tests backend (pytest)

Au premier lancement sur une base PostgreSQL vierge, créez la base de test `gearshare_test` une seule fois :

```bash
docker compose exec db sh -c 'psql -U $POSTGRES_USER -d $POSTGRES_DB'

CREATE DATABASE gearshare_test;
\q

Puis lancez la suite de tests :

docker compose run --rm backend pytest -q

### Tests frontend (UI tarifs dégressifs)

```bash
docker compose run --rm frontend python -m unittest discover -s tests -p "test_tarifs_degressifs_ui.py"
```

---

## Fonctionnalités principales (10)

### Sécurisation des prêts & tarification 
1. **État des lieux contradictoire (Check-in / Check-out) & gestion des litiges**
   - Sécurisation des prêts entre prêteur et emprunteur tout en préservant la rétrocompatibilité avec la clôture simple (`POST /reservations/{id}/terminer`).
2. **Prolongation de prêt négociée**
   - Demande d'extension de `date_fin` avec motif par l'emprunteur sur une réservation active (une seule demande en attente à la fois).
   - Vérification atomique des chevauchements en SQL (`FOR UPDATE`, `409 Conflict`), acceptation/refus par le prêteur et recalcul dynamique du tarif.
3. **Passation par code PIN éphémère**
   - Deux codes distincts à 6 chiffres (retrait visible uniquement par l'emprunteur, restitution visible uniquement par le prêteur) avec masquage strict dans les schémas Pydantic.
   - Protection anti-brute-force (verrouillage après 3 tentatives erronées).
4. **Tableau d'entraide « Recherche urgente »**
   - Annonces inversées avec budget max/jour et propositions d'objets disponibles par les membres.
   - Acceptation atomique en une seule transaction : demande `satisfaite`, autres offres `declinee`, réservation créée automatiquement.
5. **Tarif dégressif & forfaits week-end**
   - Paliers 3 jours / 7 jours et forfait week-end exact (vendredi → lundi) sans cumul, avec validation stricte des paliers.
   - Estimation publique (`GET /items/{item_id}/estimation`) et snapshot non rétroactif (`prix_total_fige` et `detail_tarification`) figé sur chaque réservation.



### Découverte, communication, modération & suivi 
6. **Favoris & alertes de disponibilité**
   - Liste d'envies avec contrainte `UNIQUE(user_id, item_id)` et accès privé (`403` sinon).
   - Alerte « M'avertir quand disponible » (espace « Mes alertes ») déclenchant une notification interne lors d'une annulation ou clôture de réservation.
7. **Catégories, tags & recherche avancée multicritères**
   - Catégories administrables (`admin` uniquement, `403` pour un `member`) et tags libres.
   - Filtrage combiné par catégorie, prix max/jour, mot-clé/tag et disponibilité réelle sur une plage de dates (`NOT EXISTS` SQL).
8. **Messagerie interne liée aux réservations**
   - Fil de discussion privé (`/reservations/{id}/messages`) strictement limité à l'emprunteur, au propriétaire et aux administrateurs (`403` sinon).
   - Validation Pydantic (`min_length=1`, `max_length=1000`), tri chronologique strict et suivi des messages non lus (`lu_at`).
9. **Espace de modération & signalements**
   - Signalement d'annonces ou de comportements abusifs (motif typé + commentaire), auto-signalement interdit et unicité `(reporter_id, item_id)`.
   - Tableau de bord `/admin/signalements` réservé aux administrateurs (`en_attente` → `valide` / `rejete`) avec suspension possible de l'annonce.
10. **Tableau de bord personnel « Mon compte » & export CSV**
    - Trois vues synthétiques strictement isolées par utilisateur : *Mes objets prêtés* (taux d'occupation), *Mes emprunts* (actifs, passés, annulés) et bilan revenus / dépenses.
    - Export CSV téléchargeable de l'historique personnel avec protection contre l'injection CSV.

---

## Commandes utiles / Dépannage

- **Arrêter l'application** :
  ```bash
  docker compose down
  ```
- **Repartir d'une base PostgreSQL totalement vide** *(utile en cas de conflit de migration sur une ancienne base locale)* :
  ```bash
  docker compose down -v
  docker compose up -d --build
  docker compose run --rm backend alembic upgrade head
  ```
- **Voir les logs en temps réel** :
  ```bash
  docker compose logs -f
  ```
