# Plan d’implémentation — Espace de modération et signalements

**Fiche** : `fiche.md`  
**Statut** : validé

## 1. Rappel du périmètre

- **User stories couvertes** : US-01 — signaler une annonce ; US-02 — examiner et traiter les dossiers ; US-03 — suspendre une annonce signalée.
- **Hors plan** : signalement autonome d’un utilisateur, suspension de compte, signalement anonyme, notifications, appel ou contestation, modification, suppression ou réouverture d’un dossier, rétablissement d’une annonce suspendue.

## 2. Décisions retenues

- Le commentaire est obligatoire, nettoyé des espaces périphériques et limité à **500 caractères**.
- Les motifs autorisés sont `arnaque`, `objet_interdit`, `comportement` et `autre`. Un dossier a un état `en_attente`, `valide` ou `rejete`.
- Une contrainte UNIQUE nommée sur `(reporter_id, item_id)` empêche un second signalement, même après traitement. Une vérification préalable améliore le message d’erreur ; la contrainte en base reste la garantie contre les doublons concurrents.
- L’auto-signalement est refusé avec **403**, conformément à la règle d’autorisation de propriété. Les doublons et les dossiers déjà traités produisent un conflit **409** ; les données invalides un **422**, les ressources absentes un **404**. L’absence d’authentification produit un **401** côté API.
- La création prend l’identité du signalant dans le compte authentifié, jamais dans le contenu envoyé par le client. Les opérations d’examen et de traitement utilisent la dépendance API `AdminUser`.
- La suspension est représentée par un booléen `Item.suspendue`, distinct de `disponible`, initialisé à `false`. Cette suspension est définitive dans le MVP : aucun parcours de rétablissement n’est ajouté.
- Une annonce suspendue est exclue des résultats publics et de sa consultation publique ; les nouvelles réservations sont bloquées. Les réservations déjà engagées ne sont pas modifiées. La même vérification couvre l’acceptation d’une proposition urgente, qui crée une réservation.
- Une décision de traitement et l’éventuelle suspension sont enregistrées dans la même transaction. Une décision `rejete` ne peut pas suspendre l’annonce.
- Routes API proposées :
  - `POST /items/{item_id}/signalements` pour créer un dossier ;
  - `GET /signalements` pour consulter les dossiers, réservé à `AdminUser` ;
  - `PATCH /signalements/{signalement_id}/traiter` pour décider et éventuellement suspendre, réservé à `AdminUser`.
- L’interface d’administration utilise la page frontend `/admin/signalements`. La liste API est paginée avec des limites bornées et inclut les dossiers traités ; l’interface distingue les dossiers en attente.
- La tête Alembic actuelle vérifiée est `a92f4d671c30`. La migration s’y rattache et ajoute le champ de suspension ainsi que la persistance des signalements. La suppression d’une annonce supprime ses signalements par cascade.

## 3. Étapes

Les commandes sont à lancer depuis `seances/seance-6-dev-agentic/tp/projet-demo`.

### Étape 1 — Persistance, modèle et migration

- **Objectif** : stocker les signalements et l’état de suspension avec des contraintes qui garantissent leur intégrité.
- **Fichiers touchés** :
  - Nouveau : `backend/app/models/signalement.py`
  - Modifier : `item.py`, `user.py`, `init.py`
  - Nouvelle migration : `backend/alembic/versions/<revision>_create_signalements_and_suspension.py`
  - Nouveau : `backend/tests/test_signalements.py`
- **Changements** :
  - Ajouter `Item.suspendue`, non modifiable dans les schémas ordinaires d’édition d’annonce, avec valeur par défaut `false`.
  - Créer le modèle `Signalement` avec `reporter_id`, `item_id`, `motif`, `commentaire`, `statut`, `created_at` et une date de traitement nullable.
  - Ajouter les relations ORM avec l’annonce et le compte signalant. La suppression de l’annonce supprime ses signalements ; la suppression du compte signalant supprime également ses données de signalement.
  - Ajouter les contraintes nommées pour le motif, l’état, la longueur du commentaire, l’unicité du couple signalant-annonce et les clés étrangères. Ajouter un index adapté à la consultation par état et date.
  - Créer une migration réversible dont `down_revision` est `a92f4d671c30`. Le `downgrade` supprime d’abord la table et ses index, puis le champ `suspendue`.
- **Tests à écrire** :
  - `test_signalement_migration_cree_contraintes_et_est_reversible` : vérifier les colonnes, contraintes, index et suppressions de la migration.
  - `test_signalement_repository_unicite_reporter_item` : vérifier qu’un signalant ne peut créer qu’un dossier par annonce.
  - `test_signalement_repository_suppression_cascade_avec_item` : vérifier la suppression des dossiers associés quand l’annonce est supprimée.
- **Critères couverts** : invariants de persistance utilisés par AC-01.1, AC-01.4 et AC-02.2 à AC-02.5.
- **Vérification** :
  ```bash
  docker compose run --rm backend pytest tests/test_signalements.py -k 'migration or repository'
  docker compose run --rm backend alembic upgrade head
  ```
  Vérifier aussi `downgrade` puis `upgrade head` sur une base jetable.

### Étape 2 — Repositories et règles métier

- **Objectif** : appliquer les règles de création et de traitement dans les services, et assurer les effets de la suspension dans les parcours métier.
- **Fichiers touchés** :
  - Nouveaux : `backend/app/repositories/signalement.py`, `backend/app/services/signalement.py`
  - Modifier : `item.py`, `item.py`, `reservation.py`, `demande_urgente.py`
  - Tests : `backend/tests/test_signalements.py`, `backend/tests/test_items.py`, `backend/tests/test_reservations.py`, `backend/tests/test_demandes_urgentes.py`
- **Changements** :
  - Le repository permet de rechercher un dossier par identifiant, de rechercher l’unicité signalant-annonce, de l’ajouter, de lister les dossiers avec l’annonce et le signalant chargés, et de le verrouiller pour traitement.
  - `SignalementService` vérifie l’existence de l’annonce, refuse l’auto-signalement avec `ForbiddenError`, crée le dossier en attente, et transforme uniquement la violation de la contrainte UNIQUE en conflit métier.
  - Le traitement verrouille le dossier, refuse les états autres que `en_attente`, valide la décision, inscrit la date de traitement et, si demandé, marque l’annonce comme suspendue dans la même transaction.
  - Le service refuse une suspension jointe à une décision `rejete`. Il n’expose aucun service de rétablissement.
  - Exclure les annonces suspendues des listes publiques et de leur consultation publique. Les recherches et estimations associées ne doivent pas révéler une annonce suspendue.
  - Refuser la création d’une réservation pour une annonce suspendue. Vérifier également l’ajout d’une proposition urgente ; l’acceptation d’une proposition reste protégée par la vérification centrale de création de réservation.
  - Une suspension ne modifie ni les réservations déjà créées ni leur cycle de vie.
- **Tests à écrire** :
  - `test_ac_01_3_service_refuse_auto_signalement`
  - `test_ac_01_4_service_refuse_doublon_apres_traitement`
  - `test_ac_02_5_service_refuse_dossier_deja_traite`
  - `test_ac_03_1_rejeter_ne_suspend_pas_item`
  - `test_ac_03_2_suspendre_masque_item_et_bloque_reservation`
  - `test_ac_03_2_refuser_proposition_urgent_sur_item_suspendu`
  - `test_ac_03_2_reservation_existante_conserve_son_etat`
- **Critères couverts** : règles métier préparatoires pour AC-01.3, AC-01.4, AC-02.2, AC-02.3, AC-02.5, AC-03.1 et AC-03.2. Les contrats HTTP seront vérifiés à l’étape 3.
- **Vérification** :
  ```bash
  docker compose run --rm backend pytest tests/test_signalements.py tests/test_items.py tests/test_reservations.py tests/test_demandes_urgentes.py -k 'signalement or suspendu or ac_03'
  ```

### Étape 3 — Schémas et API

- **Objectif** : exposer le dépôt et la modération avec validation typée et autorisations serveur.
- **Fichiers touchés** :
  - Nouveaux : `backend/app/schemas/signalement.py`, `backend/app/routers/signalements.py`
  - Modifier : `main.py`
  - Tests : `backend/tests/test_signalements.py`
- **Changements** :
  - Définir les schémas de création, de lecture et de décision. Le motif utilise un ensemble fermé de valeurs ; le commentaire est requis, nettoyé et limité à 500 caractères. La décision n’accepte que `valide` ou `rejete`.
  - Refuser dans le schéma la combinaison `rejete` et `suspendre_annonce=true`.
  - Créer le dossier à partir de l’identifiant d’annonce dans le chemin et du signalant fourni par `CurrentUser`.
  - Protéger la liste globale et le traitement par `AdminUser`. La liste présente le motif, le commentaire, le nom affiché du signalant, l’annonce, l’état et les dates, sans exposer l’e-mail du signalant.
  - La liste retourne tous les états avec pagination bornée. Enregistrer le router dans l’application.
- **Tests à écrire** :
  - `test_ac_01_1_creer_signalement_valide`
  - `test_ac_01_2_refuser_signalement_anonyme`
  - `test_ac_01_3_refuser_auto_signalement_403`
  - `test_ac_01_4_refuser_doublon_meme_apres_decision`
  - `test_ac_01_5_refuser_annonce_absente_motif_invalide_et_commentaire_absent`
  - `test_ac_02_1_admin_liste_dossiers_et_details`
  - `test_ac_02_2_valider_dossier_en_attente`
  - `test_ac_02_3_rejeter_dossier_en_attente`
  - `test_ac_02_4_refuser_liste_et_traitement_member`
  - `test_ac_02_5_refuser_retraitement`
  - `test_ac_02_6_refuser_dossier_absent`
  - `test_ac_03_1_rejet_ne_suspend_pas_annonce`
  - `test_ac_03_2_validation_suspend_annonce_si_demande`
  - `test_ac_03_3_refuser_suspension_par_member`
  - Pour chaque refus, vérifier aussi que la base n’a pas été modifiée.
- **Critères couverts** : AC-01.1 à AC-01.5, AC-02.1 à AC-02.6 et AC-03.1 à AC-03.3 au niveau API.
- **Vérification** :
  ```bash
  docker compose run --rm backend pytest tests/test_signalements.py -k 'ac_'
  ```

### Étape 4 — Interface du signalant et espace administrateur

- **Objectif** : permettre le signalement depuis une annonce et le traitement depuis l’espace réservé aux administrateurs.
- **Fichiers touchés** :
  - Modifier : `api_client.py`, `items.py`, `main.py`, `base.html`, `detail.html`
  - Nouveaux : `frontend/app/routers/signalements.py`, `frontend/app/templates/signalements/list.html`, `frontend/tests/test_signalements_ui.py`
  - Réutiliser le contrôle d’accès administrateur existant dans `categories.py` ; si nécessaire, extraire son garde-fou vers `deps.py` pour éviter de dupliquer la vérification du rôle.
- **Changements** :
  - Ajouter au client API les appels de création, consultation et traitement en transmettant le jeton explicitement.
  - Ajouter à la fiche annonce un formulaire de signalement pour les membres connectés qui ne sont pas propriétaires. Afficher les quatre motifs, un commentaire requis limité à 500 caractères et un message de confirmation seulement après réussite.
  - Afficher les erreurs de doublon, auto-signalement, annonce absente et validation sans message de succès. Une annonce suspendue ne doit plus être accessible comme annonce publique.
  - Créer la page `/admin/signalements` et ses formulaires de décision. Montrer les informations du dossier et distinguer l’état `en_attente` des dossiers traités ; proposer la suspension uniquement à la validation.
  - Refuser l’accès d’un `member` à la page et à ses actions avant de charger les données administratives. Rediriger un visiteur vers la connexion, selon le comportement existant des pages d’administration.
  - Ajouter le lien d’administration à la navigation uniquement pour le rôle `admin`.
- **Tests à écrire** :
  - `test_ac_01_1_afficher_et_soumettre_formulaire_signalement`
  - `test_ac_01_2_visiteur_invite_a_se_connecter`
  - `test_ac_01_3_proprietaire_ne_voit_pas_formulaire`
  - `test_ac_02_1_admin_consulte_dossiers_et_actions`
  - `test_ac_02_4_member_refuse_page_et_actions_admin`
  - `test_ac_02_5_dossier_traite_sans_action_de_retraitement`
  - Tester le client API : chemins, données envoyées et transmission du jeton.
- **Critères couverts** : AC-01.1 à AC-01.3, AC-02.1, AC-02.4, AC-02.5 et AC-03.1 à AC-03.3 côté interface.
- **Vérification** :
  ```bash
  docker compose run --rm frontend pytest tests/test_signalements_ui.py
  ```

## 4. Traçabilité critères → tests

| Critère | Test | Étape |
|---|---|---:|
| AC-01.1 | `test_ac_01_1_creer_signalement_valide`; `test_ac_01_1_afficher_et_soumettre_formulaire_signalement` | 3, 4 |
| AC-01.2 | `test_ac_01_2_refuser_signalement_anonyme`; `test_ac_01_2_visiteur_invite_a_se_connecter` | 3, 4 |
| AC-01.3 | `test_ac_01_3_refuser_auto_signalement_403`; `test_ac_01_3_proprietaire_ne_voit_pas_formulaire` | 3, 4 |
| AC-01.4 | `test_ac_01_4_refuser_doublon_meme_apres_decision` | 3 |
| AC-01.5 | `test_ac_01_5_refuser_annonce_absente_motif_invalide_et_commentaire_absent` | 3 |
| AC-02.1 | `test_ac_02_1_admin_liste_dossiers_et_details`; `test_ac_02_1_admin_consulte_dossiers_et_actions` | 3, 4 |
| AC-02.2 | `test_ac_02_2_valider_dossier_en_attente` | 3 |
| AC-02.3 | `test_ac_02_3_rejeter_dossier_en_attente` | 3 |
| AC-02.4 | `test_ac_02_4_refuser_liste_et_traitement_member`; `test_ac_02_4_member_refuse_page_et_actions_admin` | 3, 4 |
| AC-02.5 | `test_ac_02_5_refuser_retraitement`; `test_ac_02_5_dossier_traite_sans_action_de_retraitement` | 3, 4 |
| AC-02.6 | `test_ac_02_6_refuser_dossier_absent` | 3 |
| AC-03.1 | `test_ac_03_1_rejeter_ne_suspend_pas_item`; `test_ac_03_1_rejet_ne_suspend_pas_annonce` | 2, 3 |
| AC-03.2 | `test_ac_03_2_suspendre_masque_item_et_bloque_reservation`; `test_ac_03_2_refuser_proposition_urgent_sur_item_suspendu`; `test_ac_03_2_validation_suspend_annonce_si_demande` | 2, 3 |
| AC-03.3 | `test_ac_03_3_refuser_suspension_par_member` | 3 |

## 5. Migration et retour arrière

- La migration est réversible : son `downgrade` supprime les index et contraintes, la table `signalements` et le champ `items.suspendue`. Aucun signalement existant n’est migré.
- Le retour arrière détruit les dossiers et l’état de suspension enregistrés : ne pas lancer le downgrade en production sans sauvegarde et décision explicite.
- La suppression d’une annonce supprime ses signalements par cascade. Tester le `upgrade` et le `downgrade` sur une base jetable ; ne pas modifier les migrations déjà appliquées.

## 6. Recette manuelle

1. Comme membre connecté, ouvrir l’annonce d’un autre utilisateur, soumettre un signalement avec chacun des motifs et vérifier la confirmation.
2. Vérifier qu’un visiteur est invité à se connecter, que le propriétaire ne dispose pas du formulaire et que l’API refuse quand même une tentative d’auto-signalement.
3. Soumettre deux fois un signalement pour la même annonce ; vérifier le refus du doublon. Traiter le premier dossier, puis vérifier qu’un nouveau signalement du même membre reste refusé.
4. Comme administrateur, ouvrir `/admin/signalements`, consulter l’annonce, le motif, le commentaire et l’auteur ; valider un dossier sans suspension puis en rejeter un autre.
5. Valider un dossier avec suspension. Vérifier que l’annonce disparaît des listes et de sa page publique, qu’une nouvelle réservation est refusée et qu’une proposition urgente ne peut pas créer de réservation.
6. Vérifier qu’une réservation déjà engagée reste consultable et que son cycle de vie n’est pas modifié.
7. Comme membre connecté, tenter d’ouvrir l’espace d’administration et de traiter un dossier ; vérifier le refus et l’absence de données de modération.
8. Supprimer une annonce sur une base de test et vérifier la suppression de ses signalements par cascade.