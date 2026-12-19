# Plan d'implémentation — Tarifs dégressifs et forfaits week-end

> Le plan part de la fiche considérée validée par le demandeur et ne porte que sur le MVP.
> Chaque étape peut être implémentée, testée et relue seule, en laissant l'application dans un
> état qui marche.

**Fiche** : [fiche.md](fiche.md)  
**Statut** : en cours

## 1. Rappel du périmètre

- User stories couvertes par ce plan : US-01, US-02, US-03.
- Hors plan (renvoyé à une itération suivante) : interface d'édition d'objet (l'API `PATCH /items/{item_id}` existe déjà, mais le frontend n'a actuellement aucune route ni aucun formulaire d'édition) ; recalcul du prix lors d'une prolongation de prêt ; paliers personnalisés, tarifs saisonniers, coupons et paiement en ligne.
- Les réservations sont consultées dans le tableau de `frontend/app/templates/items/detail.html` ; il n'existe pas de page ou de template de détail de réservation séparé. Le prix figé sera donc présenté dans cette fiche objet, avec les réservations existantes.

## 2. Décisions retenues

- Forfait week-end et remise dégressive ne se cumulent pas : calculer le tarif dégressif puis comparer au forfait applicable ; retenir le montant strictement inférieur. En cas d'égalité, garder le tarif dégressif et son détail.
- Les réservations présentes avant la migration gardent `prix_total_fige = NULL` et `detail_tarification = NULL` : aucun backfill ni réécriture de l'historique.
- L'estimation `GET /items/{item_id}/estimation?date_debut=...&date_fin=...` est publique, comme les lectures catalogue `GET /items` et `GET /items/{item_id}`.
- Les règles sont modifiables par l'API propriétaire existante `PATCH /items/{item_id}`. Aucun écran d'édition d'objet ne sera créé dans le MVP ; le formulaire existant de création est enrichi.
- `date_fin` est exclusive, conformément au calcul actuel de durée `(date_fin - date_debut).days` : du vendredi au lundi représente trois jours. Un forfait est applicable uniquement à une période exacte vendredi-lundi de trois jours.
- Les calculs et montants utilisent `Decimal`, avec un arrondi monétaire à deux décimales en `ROUND_HALF_UP`. Le détail de tarif est figé au même moment que le montant sur la réservation ; il comprend au minimum la durée, le tarif journalier de base, la règle retenue, la remise éventuelle, le montant du forfait le cas échéant et le total.
- `ReservationService.create_reservation` est le point commun de création : `DemandeUrgenteService.accept_proposition` l'appelle déjà, donc l'acceptation d'une proposition urgente obtient le même snapshot sans ajouter un deuxième calcul. Une prolongation acceptée par `ProlongationService.accept` ne passe pas par cette méthode et ne modifie que `date_fin` ; en MVP, elle conserve le snapshot initial. La prise en compte du tarif dégressif sur la prolongation reste en V2.
- La sortie de `alembic heads` est `511b940c79e6 (head)`. La migration proposée est `backend/alembic/versions/e5b7c9a1d3f0_add_tarifs_degressifs.py`, avec `revision = "e5b7c9a1d3f0"` et `down_revision = "511b940c79e6"` ; aucune migration existante ne sera modifiée.
- Les contraintes SQL sont explicitement nommées : remises dans `[0, 100)`, remise 7 jours supérieure ou égale à la remise 3 jours lorsque les deux sont renseignées, forfait strictement positif s'il est renseigné, et montant figé non négatif s'il est renseigné. Les schémas Pydantic valident les valeurs reçues ; le service valide aussi la cohérence du résultat d'un `PATCH` partiel avec les règles déjà enregistrées.

## 3. Étapes

### Étape 1 — Ajouter les colonnes tarifaires et le snapshot de réservation

- **Objectif** : stocker les règles d'un objet et le montant/détail figés d'une réservation, sans casser les données existantes.
- **Fichiers touchés** :
  - `backend/alembic/versions/e5b7c9a1d3f0_add_tarifs_degressifs.py` (créé ; `down_revision = "511b940c79e6"`).
  - `backend/app/models/item.py`.
  - `backend/app/models/reservation.py`.
- **Changements** :
  - Ajouter à `items` `remise_3j_pct` et `remise_7j_pct` en `Numeric` nullable, et `forfait_weekend` en `Numeric(8, 2)` nullable.
  - Ajouter à `reservations` `prix_total_fige` en `Numeric(8, 2)` nullable et `detail_tarification` en JSON nullable.
  - Définir dans le modèle et la migration les contraintes `CHECK` nommées retenues ci-dessus, avec des règles compatibles avec les valeurs `NULL`.
  - Dans `upgrade()`, ne calculer ni écrire de snapshot historique. Dans `downgrade()`, supprimer d'abord les contraintes puis les colonnes ajoutées.
- **Tests à écrire** :
  - `test_item_model_refuse_regles_tarifaires_hors_limites` : les contraintes de base refusent les pourcentages hors limites, les paliers incohérents et le forfait nul ou négatif.
  - `test_reservation_model_accepte_snapshot_historique_null` : une réservation sans snapshot reste valide.
  - Vérifier avec la base de test l'application de la migration et son `downgrade()` puis `upgrade()`.
- **Critères d'acceptation couverts** : prérequis aux AC-01.1, AC-01.3, AC-03.1 et AC-03.2.
- **Vérification** : `docker compose run --rm backend alembic upgrade head`, puis `docker compose run --rm backend pytest -q tests/test_items.py tests/test_reservations.py`.

### Étape 2 — Valider les règles et calculer un prix déterministe

- **Objectif** : centraliser les validations et le calcul réutilisable de l'estimation au snapshot.
- **Fichiers touchés** :
  - `backend/app/schemas/item.py`.
  - `backend/app/schemas/reservation.py`.
  - `backend/app/services/item.py`.
  - `backend/app/services/reservation.py`.
  - `backend/app/repositories/item.py`.
  - `backend/app/repositories/reservation.py`.
  - `backend/tests/test_items.py`.
  - `backend/tests/test_reservations.py`.
- **Changements** :
  - Étendre `ItemCreate`, `ItemUpdate` et `ItemRead` avec les trois règles tarifaires. Valider chaque valeur et la relation entre les paliers ; dans `ItemService.update_item`, valider aussi l'ensemble formé par les champs fournis et les valeurs existantes avant d'appeler `ItemRepository.update`.
  - Implémenter `calculer_tarif_reservation` comme fonction pure dans `backend/app/services/reservation.py`. Elle prend les dates, le tarif et les règles, valide la durée, calcule le prix par jours et applique les seuils de 3 et 7 jours.
  - Comparer le forfait seulement pour une période exacte vendredi-lundi de trois jours. Ne jamais additionner forfait et remise.
  - Produire un détail structuré, sérialisable en JSON, et arrondir les montants à deux décimales avec `ROUND_HALF_UP`.
  - Étendre `ReservationRead` avec `prix_total_fige` et `detail_tarification`, tous deux nullable pour préserver la lecture des réservations historiques.
  - Dans `ReservationService.create_reservation`, calculer le prix et son détail à partir de l'objet chargé et les transmettre à `ReservationRepository.add`, sans accepter ces valeurs dans `ReservationCreate` ni depuis le corps JSON.
- **Tests à écrire** :
  - `test_calculer_tarif_reservation_applique_paliers_et_arrondi_decimal` : 1-2 jours au plein tarif, 3-6 jours à -20 %, 7 jours ou plus à -35 %, y compris un cas d'arrondi.
  - `test_calculer_tarif_reservation_retenu_forfait_weekend_seulement_si_moins_cher` : vendredi-lundi et forfait plus avantageux ; vérifier également que le tarif dégressif est retenu lorsque le forfait est plus cher ou égal.
  - `test_ac_03_1_snapshot_prix_et_detail_inchanges_apres_modification_item` : après changement du tarif et suppression des remises, le montant et le détail enregistrés restent identiques.
  - `test_ac_03_2_acceptation_proposition_urgente_fige_le_meme_snapshot` : l'acceptation via `DemandeUrgenteService.accept_proposition` passe par `ReservationService.create_reservation` et enregistre un snapshot calculé avec les mêmes règles.
  - `test_prolongation_acceptee_conserve_snapshot_initial_en_mvp` : `ProlongationService.accept` modifie les dates sans recalculer le montant figé.
- **Critères d'acceptation couverts** : AC-03.1, AC-03.2 ; logique de calcul préparatoire à AC-02.1 et AC-02.2.
- **Vérification** : `docker compose run --rm backend pytest -q tests/test_items.py tests/test_reservations.py tests/test_demandes_urgentes.py tests/test_prolongations.py`.

### Étape 3 — Exposer la configuration et l'estimation dans l'API

- **Objectif** : permettre de configurer les règles via les contrats Item existants et d'obtenir publiquement une estimation complète.
- **Fichiers touchés** :
  - `backend/app/routers/items.py`.
  - `backend/app/services/item.py`.
  - `backend/app/services/reservation.py`.
  - `backend/app/schemas/reservation.py`.
  - `backend/tests/test_items.py`.
  - `backend/tests/test_reservations.py`.
- **Changements** :
  - Conserver `POST /items` (`201 Created`) et `PATCH /items/{item_id}` (`200 OK`) ; leurs payloads et réponses exposent les règles tarifaires via `ItemCreate`, `ItemUpdate` et `ItemRead` déjà utilisés par les routes.
  - Maintenir les dépendances `CurrentUser` sur création et mise à jour. `ItemService` refuse la modification par un non-propriétaire avec `ForbiddenError` ; l'identité vient du jeton et non du payload.
  - Ajouter `GET /items/{item_id}/estimation` à `backend/app/routers/items.py`, avec `date_debut` et `date_fin` en paramètres typés. Déléguer la recherche d'objet et le calcul à `ReservationService`, retourner `404` pour un objet absent et `422` pour une période invalide.
  - Définir le schéma de réponse de l'estimation dans `backend/app/schemas/reservation.py`, et retourner les mêmes champs de détail que ceux persistés sur une réservation.
  - Garder l'estimation publique, cohérente avec `get_item`, et ne pas introduire de route frontend d'édition.
- **Tests à écrire** :
  - `test_ac_01_1_creer_et_modifier_regles_tarifaires_item` : création `201`, mise à jour propriétaire `200`, règles persistées et renvoyées dans `ItemRead`.
  - `test_ac_01_2_modifier_regles_tarifaires_refuse_anonyme_et_non_proprietaire` : `401` sans authentification et `403` pour un autre utilisateur.
  - `test_ac_01_3_regles_tarifaires_incoherentes_retourne_422` : remise négative ou supérieure/égale à 100, palier 7 jours inférieur au palier 3 jours, forfait nul ou négatif.
  - `test_ac_02_1_estimation_retourne_prix_et_detail_pour_chaque_palier` : vérifier la réponse d'estimation pour les trois durées et son détail.
  - `test_ac_02_2_estimation_retient_forfait_weekend_plus_avantageux` : confirmer le forfait attendu pour vendredi-lundi à 12,00 €/jour avec forfait à 25,00 €.
  - `test_ac_02_3_estimation_refuse_dates_invalides_et_item_absent` : dates invalides en `422`, objet absent en `404`.
- **Critères d'acceptation couverts** : AC-01.1, AC-01.2, AC-01.3, AC-02.1, AC-02.2, AC-02.3.
- **Vérification** : `docker compose run --rm backend pytest -q tests/test_items.py tests/test_reservations.py`.

### Étape 4 — Intégrer le formulaire et le détail tarifaire dans le frontend

- **Objectif** : permettre de renseigner les règles à la création d'un objet, prévisualiser le prix avant réservation et consulter le snapshot existant.
- **Fichiers touchés** :
  - `frontend/app/api_client.py`.
  - `frontend/app/routers/items.py`.
  - `frontend/app/templates/items/form.html`.
  - `frontend/app/templates/items/detail.html`.
  - `frontend/tests/test_tarifs_degressifs_ui.py` (créé).
- **Changements** :
  - Ajouter les trois champs optionnels au formulaire existant de création et à son payload vers `POST /items`. Conserver l'affichage des erreurs `422` et des valeurs saisies.
  - Ajouter à `ApiClient` une méthode sans état appelant `GET /items/{item_id}/estimation` avec les dates passées en paramètres.
  - Étendre le handler frontend `item_detail_page` et son contexte pour demander une estimation lorsque les deux dates sont présentes ; afficher le prix de base, la règle/remise ou le forfait retenu, et le total avant soumission de la réservation.
  - Dans le tableau de réservations de `items/detail.html`, afficher le montant et le détail figés pour les réservations qui en ont un ; laisser un affichage neutre pour les réservations historiques à `NULL`. Ne pas calculer le total dans le template.
  - Respecter les formulaires POST existants et la redirection `303` après création ; ne pas créer d'écran d'édition dans le périmètre décidé.
- **Tests à écrire** :
  - `test_ui_creation_item_affiche_et_transmet_regles_tarifaires` : les champs existent et le POST transmet leurs valeurs.
  - `test_ui_estimation_affiche_detail_avant_reservation` : la fiche montre la règle et le prix renvoyés par le backend avant confirmation.
  - `test_ui_reservation_affiche_snapshot_et_supporte_historique_null` : afficher le snapshot sauvegardé sans recalcul, et ne pas échouer si le prix historique est absent.
- **Critères d'acceptation couverts** : AC-01.1, AC-02.1, AC-02.2, AC-03.1, AC-03.2 — parcours UI complémentaires ; les statuts, validations et règles métier restent couverts par les tests API et service ci-dessus.
- **Vérification** : `docker compose run --rm backend pytest -q` puis `docker compose run --rm frontend python -m unittest discover -s tests -p "test_tarifs_degressifs_ui.py"`.

## 4. Traçabilité critères → tests

| Critère | Test | Étape |
|---|---|---|
| AC-01.1 | `test_ac_01_1_creer_et_modifier_regles_tarifaires_item` | 3 |
| AC-01.2 | `test_ac_01_2_modifier_regles_tarifaires_refuse_anonyme_et_non_proprietaire` | 3 |
| AC-01.3 | `test_ac_01_3_regles_tarifaires_incoherentes_retourne_422` | 3 |
| AC-02.1 | `test_ac_02_1_estimation_retourne_prix_et_detail_pour_chaque_palier` | 3 |
| AC-02.2 | `test_ac_02_2_estimation_retient_forfait_weekend_plus_avantageux` | 3 |
| AC-02.3 | `test_ac_02_3_estimation_refuse_dates_invalides_et_item_absent` | 3 |
| AC-03.1 | `test_ac_03_1_snapshot_prix_et_detail_inchanges_apres_modification_item` | 2 |
| AC-03.2 | `test_ac_03_2_acceptation_proposition_urgente_fige_le_meme_snapshot` | 2 |

## 5. Migration et retour arrière

- **Révision** : `e5b7c9a1d3f0`, chaînée à la tête vérifiée `511b940c79e6`.
- **Upgrade** : ajouter les colonnes et contraintes nommées à `items` et `reservations`. Les nouvelles règles d'item sont nullables ; les colonnes de snapshot des réservations sont nullables. Aucune valeur historique n'est calculée ou réécrite.
- **Downgrade** : supprimer les contraintes, puis les colonnes ajoutées. Le schéma revient à son état précédent, mais les règles tarifaires et snapshots créés depuis la migration sont perdus ; exporter ces données avant retour arrière si elles doivent être conservées.
- **Annulation après livraison** : désactiver d'abord le formulaire de réservation avec estimation et les champs d'administration des tarifs, puis retirer le contrat, le calcul et les champs de réponse. Sauvegarder si nécessaire les règles et snapshots avant d'exécuter `alembic downgrade 511b940c79e6`. Les réservations restent valides, mais perdent leur montant/détail figés après suppression des colonnes.

## 6. Recette manuelle

1. Créer un objet à `10.00 € / jour` avec une remise 3 jours à `20 %` et une remise 7 jours à `35 %`. Vérifier que les règles sont visibles dans l'objet retourné.
2. Tenter de créer puis de modifier des règles avec une remise hors limites, un palier de 7 jours inférieur au palier de 3 jours et un forfait nul. Vérifier la réponse `422`. Tenter une modification sans session puis avec le compte d'un tiers : vérifier `401` puis `403`.
3. En tant qu'emprunteur, demander une estimation pour 2, 3, 6 et 7 jours. Vérifier respectivement le plein tarif, `-20 %`, `-20 %` et `-35 %`, avec le détail du calcul.
4. Configurer un objet à `12.00 € / jour` avec forfait week-end `25.00 €`. Estimer du vendredi au lundi : vérifier le forfait de `25.00 €`. Tester aussi un forfait supérieur et égal au tarif dégressif et vérifier que le forfait n'est pas appliqué.
5. Soumettre une réservation avec tarif dégressif, puis modifier le tarif journalier et retirer la remise de l'objet. Vérifier que la réservation garde son montant et son détail initiaux.
6. Accepter une proposition de Recherche urgente pour un autre objet configuré. Vérifier que la réservation créée possède le snapshot calculé par les mêmes règles.
7. Afficher la fiche objet : vérifier le détail de l'estimation avant confirmation, puis le montant figé dans la réservation après création. Vérifier que les réservations historiques sans snapshot ne provoquent pas d'erreur ni de montant calculé a posteriori.
8. Accepter une prolongation d'une réservation avec snapshot et vérifier que la date est prolongée sans modifier le montant/détail initial, conformément au MVP.
