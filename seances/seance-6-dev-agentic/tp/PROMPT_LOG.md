# Journal de processus agentic & traces de prompts — GearShare

Ce document décrit la méthode de développement assisté par IA mise en place sur le projet **GearShare** (10 fonctionnalités : 5 côté sécurisation des prêts & tarification, 5 côté découverte, communication, modération & tableau de bord), ainsi que des exemples concrets de prompts, d'itérations et de retours critiques.

---

## 1. Notre workflow agentic (répété sur chaque fonctionnalité)

Pour les 10 fonctionnalités du projet, nous avons appliqué la **même boucle incrémentale** afin de garder un contrôle total sur l'architecture, la base de données et les tests :

1. **Prompt initial & fiche feature (`fiche.md`)** : description du besoin métier, des règles de gestion, des contraintes de sécurité et des cas limites avant toute ligne de code.
2. **Plan d'implémentation (`plan.md`)** : génération d'un plan découpé en étapes strictes (DB/modèles → schémas/services → routes API → frontend/UI) à partir du *vrai code* du dépôt et de la dernière tête Alembic (`alembic heads`).
3. **Exécution étape par étape avec validation humaine** : l'agent n'exécute qu'**une seule étape à la fois**, lance les tests ciblés et s'arrête pour relecture avant de passer à l'étape suivante.
4. **Revue de code indépendante & recette manuelle** : vérification des tests backend (`pytest`) et frontend (`unittest`), test manuel dans le navigateur (`http://localhost:8080`) et Swagger (`http://localhost:8000/docs`).
5. **Intégration `main`, correction des conflits & merge Alembic** : alignement de la branche feature avec `origin/main`, résolution des conflits en conservant les deux fonctionnalités, fusion des têtes Alembic si nécessaire et validation finale avant Pull Request.

---

## 2. Cadre et instructions projet imposés à l'agent

À chaque session, l'agent devait respecter ces contraintes non négociables :
- **Architecture existante** : séparation stricte `models` / `schemas` / `repositories` / `services` / `routers`.
- **Intégrité des données** : utilisation de `Decimal` (`ROUND_HALF_UP`) pour tous les calculs monétaires (pas de `float`), contraintes SQL nommées (`CHECK`, `UNIQUE`), migrations Alembic réversibles.
- **Rétrocompatibilité & non-rétroactivité** : les réservations historiques sans snapshot (`NULL`) ne doivent pas casser l'affichage, et aucun recalcul de `prix_total_fige` n'est fait côté frontend.
- **Vérification systématique** : aucune étape n'est validée sans exécution réelle des commandes (`alembic upgrade head`, `pytest`, `unittest`, `git diff --check`).

---

## 3. Traces de prompts clés & itérations (exemple : Feature 5 « Tarifs dégressifs »)

### Étape 0 — Génération du plan d'implémentation (sans écrire de code)
> **Prompt :**
> « À partir de `docs/features/tarifs-degressifs/fiche.md` (statut validée), crée `docs/features/tarifs-degressifs/plan.md` en respectant strictement le gabarit de plan d'implémentation du projet.
> Inspecte d'abord le vrai code du dépôt pour que chaque nom de fichier, classe, route et migration colle exactement à l'existant :
> - Dernière révision Alembic (`alembic heads`) pour chaîner la nouvelle migration proprement.
> - `backend/app/models/item.py`, `backend/app/models/reservation.py`, `schemas/`, `services/reservation.py`, `routers/items.py`.
> - Vérifie comment les prolongations (`prolongation_pret`) et l'acceptation de demande urgente (`DemandeUrgenteService`) interagissent avec `ReservationService.create_reservation`.
> - Frontend : formulaires de création/édition d'item et fiche détail d'item / réservation.
> N'écris aucun code pour le moment : crée uniquement `docs/features/tarifs-degressifs/plan.md` et signale-moi s'il reste des points ambigus à trancher avant l'implémentation. »

* **Résultat / itération** : l'agent a vérifié la tête Alembic (`511b940c79e6`), rédigé `plan.md` en 4 étapes sans toucher au code, et a signalé une incohérence documentaire (`fiche.md` était encore marquée « brouillon »).

### Étape 1 — Migration Alembic réversible & modèles SQL
> **Prompt :**
> « Je valide ce plan.
> 1. Passe `docs/features/tarifs-degressifs/fiche.md` au statut `validée` et `docs/features/tarifs-degressifs/plan.md` au statut `en cours`.
> 2. Implémente uniquement **l'Étape 1** du plan :
>    - Créer la migration réversible `backend/alembic/versions/e5b7c9a1d3f0_add_tarifs_degressifs.py` (`down_revision = "511b940c79e6"`).
>    - Ajouter les colonnes nullables et contraintes `CHECK` nommées sur `backend/app/models/item.py` et `backend/app/models/reservation.py`.
>    - Ajouter les deux tests prévus (`test_item_model_refuse_regles_tarifaires_hors_limites`, `test_reservation_model_accepte_snapshot_historique_null`).
> Vérifie avec `alembic upgrade head` et `pytest -q tests/test_items.py tests/test_reservations.py`, puis arrête-toi pour que je relise avant l'Étape 2. »

* **Résultat / vérification** : migration créée et appliquée, **33 tests réussis**, `git diff --check` propre.

### Étape 2 — Logique métier pure, validations Pydantic & snapshot figé
> **Prompt :**
> « L'Étape 1 est relue et validée. Passe uniquement à **l'Étape 2** du plan :
> - Étendre `ItemCreate`, `ItemUpdate` et `ItemRead` avec validation des bornes et cohérence entre paliers (y compris dans `ItemService.update_item` avec les valeurs existantes).
> - Implémenter la fonction pure `calculer_tarif_reservation` dans `backend/app/services/reservation.py` (`Decimal` + `ROUND_HALF_UP`, paliers 3j / 7j, forfait week-end exact vendredi-lundi de 3 jours sans cumul).
> - Figer automatiquement `prix_total_fige` et `detail_tarification` dans `ReservationService.create_reservation` sans les exposer dans `ReservationCreate`.
> - Ajouter les 5 tests prévus (paliers/arrondi, forfait week-end, `AC-03.1`, `AC-03.2` via `DemandeUrgenteService.accept_proposition`, prolongation inchangée en MVP).
> Vérifie avec `pytest`, puis arrête-toi avant l'Étape 3. »

* **Résultat / vérification** : l'agent a repéré et adapté un appel direct au repository dans `tests/test_passations.py` pour garder la suite cohérente. **100 tests** demandés + **19 tests** de passation réussis.

### Étape 3 — API REST publique d'estimation
> **Prompt :**
> « L'Étape 2 est relue et validée. Passe uniquement à **l'Étape 3** du plan :
> - Exposer la configuration des règles tarifaires sur `POST /items` (201) et `PATCH /items/{item_id}` (200).
> - Ajouter le schéma de réponse d'estimation dans `backend/app/schemas/reservation.py`.
> - Ajouter l'endpoint public `GET /items/{item_id}/estimation?date_debut=...&date_fin=...` (`404` si objet absent, `422` si période invalide).
> - Ajouter les 6 tests API correspondant à la table de traçabilité (`test_ac_01_1_...` à `test_ac_02_3_...`).
> Vérifie avec `pytest`, puis arrête-toi avant l'Étape 4. »

* **Résultat / vérification** : **50 tests réussis**, routes et schémas alignés avec la fiche.

### Étape 4 — Frontend Jinja2 & tests UI
> **Prompt :**
> « L'Étape 3 est relue et validée. Passe uniquement à **l'Étape 4** (finale) du plan :
> - Ajouter les 3 champs tarifaires optionnels au formulaire de création `items/form.html`.
> - Ajouter la méthode sans état dans `frontend/app/api_client.py` pour `GET /items/{item_id}/estimation`.
> - Étendre `item_detail_page` et `items/detail.html` pour prévisualiser le prix/remise avant réservation et afficher `prix_total_fige` sans recalcul (affichage neutre si `NULL`).
> - Ajouter les 3 tests UI dans `frontend/tests/test_tarifs_degressifs_ui.py` et passer `plan.md` au statut `livré`. »

* **Résultat / itération** : au premier passage, 1 test UI a échoué (l'assertion vérifiait la clé interne `forfait_weekend` au lieu du libellé affiché *« Forfait week-end appliqué. »*). Après correction ciblée : **3/3 tests UI passés** et **220 tests backend passés**.

### Étape 5 — Intégration avec `origin/main` & résolution de conflits
> **Prompt :**
> « Un `git merge origin/main` est en cours sur la branche `feature/tarifs-degressifs` avec 3 conflits de contenu dans :
> - `backend/app/services/item.py`
> - `backend/app/services/reservation.py`
> - `frontend/app/api_client.py`
> Résous ces 3 conflits en conservant à la fois les ajouts de `origin/main` et nos ajouts `tarifs-degressifs`. Vérifie `git diff --check`, les têtes Alembic (`alembic heads`) et lance `pytest` + les tests UI. »

* **Résultat / intervention humaine** : conflits résolus en préservant les alertes de disponibilité et les tarifs dégressifs (**243 tests backend** + **3 tests UI** au vert). L'agent a signalé **2 têtes Alembic** (`e5b7c9a1d3f0` et `f31a9c2e7b40`), que nous avons fusionnées manuellement via `alembic merge heads` (`f6cc15a794c6`).

---

## 4. Recul critique : limites rencontrées & interventions humaines

L'IA a fortement accéléré le développement, mais elle n'a jamais été utilisée en « boîte noire ». Plusieurs points ont nécessité une intervention ou une correction humaine :

- **Test UI désynchronisé du libellé affiché** : lors de l'Étape 4, l'agent avait testé une clé technique interne au lieu du texte utilisateur réel. Il a fallu vérifier la sortie d'échec et corriger l'assertion.
- **Migration `f42a9b16c0e1_add_user_role.py` sur une base déjà peuplée** : la contrainte `CHECK (role IN ('member', 'admin'))` a échoué localement après le pull de `main` à cause d'anciennes lignes en base. Résolu par une réinitialisation propre du volume PostgreSQL (`docker compose down -v`).
- **Incompatibilités mineures sous Windows / PowerShell** : certaines commandes `sh -c 'psql ...'` proposées par l'agent échouaient à cause de l'échappement des guillemets dans PowerShell, et un `Apply Patch` a dupliqué un chemin relatif pendant le merge. Nous avons contourné ces points en passant en `psql` interactif et en vérifiant systématiquement chaque diff.
- **Double tête Alembic après merge de branches parallèles** : la fusion Git textuelle ne suffit pas pour SQLAlchemy/Alembic. La détection explicite via `alembic heads` puis la génération de `f6cc15a794c6` ont été indispensables pour garantir un `alembic upgrade head` sans erreur.

---

## 5. Bilan

- **Ce qui a très bien fonctionné** : le découpage en étapes validées une par une (`plan.md` → Étape 1 à 4 → revue → recette manuelle) a évité les régressions et maintenu une excellente traçabilité entre la spec, le code et les tests (**243 tests backend + 3 tests UI**).
- **Ce qu'on améliorerait sur un prochain projet** : centraliser plus tôt les migrations Alembic pour limiter les merges de têtes entre branches parallèles, et documenter dès le départ les commandes adaptées à PowerShell et macOS/Linux dans le `README.md`.
