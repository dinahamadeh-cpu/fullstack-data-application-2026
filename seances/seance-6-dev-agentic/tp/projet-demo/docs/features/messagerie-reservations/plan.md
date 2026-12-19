# Plan d’implémentation — Messagerie par réservation

**Fiche source** : `fiche.md`  
**Modèle suivi** : `plan-implementation.md`  
**Statut** : validée

## 1. Rappel du périmètre

- **User stories couvertes** : US-01, US-02 et US-03.
- **Hors plan** : notifications e-mail/push, temps réel, présence, pièces jointes, recherche et conversations de groupe.
- Le badge de messages non lus est **par réservation**. Pas de boîte de réception globale.

## 2. Décisions retenues

- La réservation identifie le fil logique : pas de ligne dédiée pour les conversations vides. Toute réservation peut afficher un fil vide ; les messages sont enregistrés au premier envoi.
- Les messages sont ordonnés par date de création croissante, puis par identifiant pour stabiliser l’ordre en cas d’égalité.
- À l’ouverture du fil par un participant, seuls ses messages reçus de l’autre participant passent à « lus ». La lecture par un administrateur ne modifie aucun état de lecture. Les messages d’administrateur ne sont pas inclus dans les badges des participants.
- Une réservation annulée reste consultable en lecture seule. Seul le statut existant `annulee` bloque l’envoi ; aucun statut `refusée` n’est ajouté au MVP.
- Les messages composés uniquement d’espaces sont refusés après suppression des espaces périphériques.
- La suppression d’une réservation ou d’un compte supprime aussi les messages associés, conformément à l’arbitrage de la fiche.
- Choix technique pour le badge par réservation : un endpoint de synthèse renvoie en une seule réponse les nombres de messages non lus des réservations de l’utilisateur. Il ne révèle aucun contenu et ne marque rien comme lu.

## 3. Étapes

### Étape 1 — Ajouter le modèle et la migration

- **Objectif** : persister les messages liés à une réservation et permettre le déploiement et le retour arrière du schéma.
- **Fichiers touchés** :
  - Nouveau `backend/app/models/message.py`.
  - `reservation.py`, `user.py` et `models/init.py`.
  - Nouvelle révision `backend/alembic/versions/<revision>_create_messages.py`.
  - Nouveau `backend/tests/test_messages.py`.
- **Changements** :
  - Ajouter une entité message avec réservation, auteur, contenu, `created_at` et `lu_at`.
  - Ajouter les clés étrangères avec suppression en cascade, une contrainte de longueur et un index adapté à l’ordre `(reservation_id, created_at, id)`.
  - Enregistrer le modèle dans les imports utilisés par Alembic et les tests.
  - La migration ne nécessite aucun backfill ; son `downgrade` supprime l’index et la table ajoutés.
- **Tests à écrire** :
  - `test_message_migration_round_trip` : vérifie la création du schéma et son retrait au downgrade.
  - `test_message_model_cascades_with_reservation` : vérifie la suppression des messages avec leur réservation.
- **Critères couverts** : aucun directement ; cette étape établit le stockage requis par les étapes suivantes.
- **Vérification** : `docker compose run --rm backend pytest -q tests/test_messages.py -k migration`

### Étape 2 — Ajouter la validation et les règles métier

- **Objectif** : centraliser les contrôles d’accès, de contenu, d’ordre et de lecture.
- **Fichiers touchés** :
  - Nouveaux `backend/app/schemas/message.py`, `backend/app/repositories/message.py` et `backend/app/services/message.py`.
  - `exceptions.py`, seulement si une erreur métier existante ne convient pas.
  - `backend/tests/test_messages.py`.
- **Changements** :
  - Valider et normaliser le contenu avant enregistrement ; refuser le contenu vide après normalisation et toute valeur dépassant 1 000 caractères.
  - Autoriser l’emprunteur, le propriétaire de l’objet lié et l’administrateur ; dériver l’auteur du compte authentifié.
  - Refuser l’envoi si la réservation est annulée, tout en permettant la consultation de l’historique.
  - Pour un participant, marquer comme lus uniquement les messages reçus de l’autre participant. La consultation par un administrateur ne modifie aucun `lu_at`.
  - Calculer les nombres non lus par réservation uniquement pour les participants ; exclure les messages d’administrateur de ces nombres.
- **Tests à écrire** :
  - `test_message_schema_rejects_empty_and_over_1000` : couvre contenu vide, espaces seulement, 1 001 caractères et limites valides.
  - `test_message_service_allows_only_participants_or_admin` : vérifie les rôles, la réservation absente et l’absence d’accès pour un tiers.
  - `test_message_service_blocks_post_on_cancelled_reservation_but_keeps_read_access`.
  - `test_message_service_marks_only_incoming_participant_messages_read`.
- **Critères couverts** : logique métier pour AC-01.2 à AC-01.6, AC-02.1 à AC-02.4 et AC-03.1 à AC-03.3.
- **Vérification** : `docker compose run --rm backend pytest -q tests/test_messages.py -k "schema or service"`

### Étape 3 — Exposer les opérations de messagerie

- **Objectif** : rendre le fil et son indicateur par réservation accessibles de manière authentifiée et autorisée.
- **Fichiers touchés** :
  - `reservations.py` et `main.py`, si un routeur séparé doit être enregistré.
  - `test_messages.py`.
- **Changements** :
  - Ajouter la consultation et l’envoi des messages d’une réservation.
  - La consultation par un participant marque ses messages entrants comme lus ; la consultation par un administrateur est sans effet sur les états de lecture.
  - Ajouter une synthèse des nombres non lus par réservation pour l’utilisateur courant. Elle ne renvoie pas les messages et n’altère pas leur état.
  - Placer la route statique de synthèse avant les routes avec identifiant dynamique afin d’éviter qu’elle soit interprétée comme un identifiant de réservation.
  - Garder des réponses distinctes pour authentification absente, accès interdit, réservation introuvable et donnée invalide.
- **Tests à écrire** :
  - `test_ac_01_1_reservation_exposes_empty_message_thread`.
  - `test_ac_01_2_message_author_and_stable_order`.
  - `test_ac_01_4_third_party_cannot_read_or_post` et `test_ac_01_5_messages_require_authentication`.
  - `test_ac_01_6_missing_reservation_has_no_thread`.
  - `test_ac_02_1_open_marks_incoming_read_and_refreshes_count` et `test_ac_02_4_outsider_cannot_read_unread_count`.
  - `test_ac_03_1_admin_can_read_and_post_as_self`.
  - `test_cancelled_thread_is_read_only`.
- **Critères couverts** : AC-01.1, AC-01.2, AC-01.4 à AC-01.6, AC-02.1, AC-02.3, AC-02.4 et AC-03.1 à AC-03.3. AC-01.3 et AC-02.2 sont vérifiés par les tests métier de l’étape 2.
- **Vérification** : `docker compose run --rm backend pytest -q tests/test_messages.py`

### Étape 4 — Intégrer le fil et les badges au frontend

- **Objectif** : permettre aux participants et aux administrateurs de consulter et d’utiliser les fils depuis l’interface.
- **Fichiers touchés** :
  - `api_client.py`.
  - `reservations.py`, `items.py` et `detail.html`.
  - Nouveau `frontend/app/templates/reservations/messages.html`.
  - Nouveau `frontend/tests/test_messagerie_ui.py`.
- **Changements** :
  - Ajouter un lien vers le fil dans chaque réservation affichée, uniquement pour l’emprunteur, le propriétaire ou l’administrateur.
  - Afficher le badge correspondant à chaque réservation pour ses participants, à partir de la synthèse chargée en une requête.
  - Ajouter la page chronologique et le formulaire de message ; afficher les erreurs de validation ou d’accès sans perdre le contexte de la réservation.
  - Charger le rôle du compte pour présenter les liens aux administrateurs. Un simple rechargement suffit pour actualiser les messages et badges.
- **Tests à écrire** :
  - `test_ac_ui_thread_link_visible_only_to_authorized_users` : emprunteur, propriétaire, administrateur et tiers.
  - `test_ac_ui_badge_is_per_reservation_and_refreshes_after_read`.
  - `test_ac_ui_thread_displays_messages_and_validation_errors`.
  - `test_ac_ui_admin_can_post_without_marking_participant_messages_read`.
- **Critères couverts** : affichage et parcours utilisateur de tous les AC-01, AC-02 et AC-03.
- **Vérification** : `docker compose run --rm frontend pytest -q tests/test_messagerie_ui.py`, puis `docker compose run --rm backend pytest -q tests/test_messages.py tests/test_reservations.py`.

## 4. Traçabilité critères → tests

| Critère | Test | Étape |
|---|---|---:|
| AC-01.1 | `test_ac_01_1_reservation_exposes_empty_message_thread` | 3 |
| AC-01.2 | `test_ac_01_2_message_author_and_stable_order` | 2, 3 |
| AC-01.3 | `test_message_schema_rejects_empty_and_over_1000` | 2 |
| AC-01.4 | `test_ac_01_4_third_party_cannot_read_or_post` | 2, 3 |
| AC-01.5 | `test_ac_01_5_messages_require_authentication` | 3 |
| AC-01.6 | `test_ac_01_6_missing_reservation_has_no_thread` | 2, 3 |
| AC-02.1 | `test_ac_02_1_open_marks_incoming_read_and_refreshes_count` | 2, 3 |
| AC-02.2 | `test_message_service_marks_only_incoming_participant_messages_read` | 2 |
| AC-02.3 | `test_ac_02_3_admin_read_does_not_change_participant_receipts` | 2, 3 |
| AC-02.4 | `test_ac_02_4_outsider_cannot_read_unread_count` | 3 |
| AC-03.1 | `test_ac_03_1_admin_can_read_and_post_as_self` | 2, 3 |
| AC-03.2 | `test_ac_03_2_non_admin_non_participant_is_refused` | 2, 3 |
| AC-03.3 | `test_ac_03_3_admin_read_preserves_participant_receipts` | 2, 3 |

## 5. Migration et retour arrière

- La migration est réversible : son `downgrade` supprime les index et la nouvelle table des messages.
- Aucun enregistrement existant n’est transformé ou créé ; les fils vides sont représentés par l’absence de messages pour la réservation.
- Un retour arrière après mise en production supprime les messages enregistrés. Avant downgrade, sauvegarder les données si leur conservation est nécessaire ; sinon, restaurer la migration et l’application ensemble.

## 6. Recette manuelle

1. Créer une réservation avec un compte emprunteur et ouvrir la fiche de l’objet avec le compte propriétaire ; vérifier que le même fil est accessible depuis la réservation.
2. Envoyer un message valide, puis vérifier qu’il apparaît avec son auteur. Envoyer un second message et contrôler l’ordre chronologique.
3. Vérifier qu’un message vide, composé d’espaces ou dépassant 1 000 caractères est refusé.
4. Avec l’autre participant, actualiser la page : vérifier le badge sur cette réservation, ouvrir le fil, puis vérifier que le badge disparaît après consultation.
5. Avec un administrateur, consulter puis poster un message ; vérifier que le badge et l’état de lecture des participants ne changent pas.
6. Annuler la réservation : vérifier que l’historique reste consultable et que l’envoi est bloqué.
7. Tenter d’ouvrir et d’utiliser le fil avec un tiers connecté puis sans connexion ; vérifier qu’aucun message ni compteur ne leur est révélé.
