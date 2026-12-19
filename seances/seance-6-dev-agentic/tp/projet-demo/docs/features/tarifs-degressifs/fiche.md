# Fiche feature — Tarif dégressif & forfaits week-end

**Statut :** validée
**Auteurs :** Achveiya Appudurai,
**Date :** 2026-12-19

## 1. Le problème
- Sur GearShare, le tarif d'un objet est aujourd'hui strictement linéaire (`nb_jours * tarif_jour`). Les prêteurs ne peuvent pas encourager les locations de plusieurs jours ou du week-end avec un prix attractif, et les emprunteurs paient plein tarif même sur des durées longues.
- De plus, si un propriétaire modifie ultérieurement le tarif de son annonce, le modèle `Reservation` ne fige pas le prix total calculé lors de la réservation.

## 2. L'hypothèse et la métrique
Si nous permettons aux propriétaires de configurer des paliers de remise dégressive (dès 3 jours, dès 7 jours) et/ou un forfait week-end (vendredi → lundi) et que nous figeons le prix total sur chaque réservation, alors les durées moyennes de réservation augmenteront sans litige de facturation rétroactive.
- **Métrique :** durée moyenne des réservations sur les annonces ayant une règle tarifaire active, et part des annonces utilisant au moins un palier ou un forfait week-end.

## 3. Les utilisateurs concernés
- **Prêteur (propriétaire) :** souhaite rendre son annonce plus attractive sur la durée ou le week-end, avec des règles simples et cohérentes.
- **Emprunteur :** souhaite voir immédiatement la remise appliquée et le détail du calcul avant de confirmer sa réservation, avec la garantie que le prix ne changera plus après validation.

## 4. User stories et critères d'acceptation

### US-01 — Configurer des paliers dégressifs et un forfait week-end sur un objet
En tant que **prêteur**, je veux définir optionnellement sur mon objet une remise dès 3 jours, une remise dès 7 jours et un forfait week-end afin d'inciter aux locations longues ou de fin de semaine.

- **AC-01.1**
  - Given un propriétaire authentifié (Alice)
  - When elle crée ou met à jour son objet avec `remise_3j_pct=20`, `remise_7j_pct=35` et `forfait_weekend=25.00`
  - Then l'objet est enregistré avec ces règles (`200 OK` / `201 Created`).
- **AC-01.2**
  - Given un utilisateur non connecté ou qui n'est pas le propriétaire de l'objet
  - When il tente de modifier les règles tarifaires de l'objet
  - Then l'API refuse avec `401 Unauthorized` ou `403 Forbidden`.
- **AC-01.3**
  - Given Alice configure des paliers incohérents (`remise_3j_pct < 0` ou `>= 100`, `remise_7j_pct < remise_3j_pct`, ou `forfait_weekend <= 0`)
  - When elle soumet l'objet
  - Then l'API refuse avec `422 Unprocessable Entity` (impossible d'avoir un palier 7 jours plus cher par jour que le palier 3 jours).

### US-02 — Calculer et prévisualiser le prix déterministe côté backend
En tant qu'**emprunteur**, je veux voir le prix total calculé par le backend et le détail de la remise avant de confirmer une réservation afin de connaître exactement ce que je vais payer.

- **AC-02.1**
  - Given un objet à `10.00 €/jour` avec `remise_3j_pct=20`, `remise_7j_pct=35`
  - When un emprunteur demande une estimation / réserve pour 1 à 2 jours, 3 à 6 jours, puis 7 jours ou plus
  - Then le backend calcule respectivement plein tarif, `-20 %`, puis `-35 %`, avec un détail clair du tarif de base et de la remise appliquée.
- **AC-02.2**
  - Given un objet avec `forfait_weekend=25.00` et `tarif_jour=12.00`
  - When un emprunteur réserve exactement du vendredi au lundi (3 jours)
  - Then le forfait week-end (`25.00 €`) est appliqué s'il est plus avantageux que le calcul dégressif standard (`36.00 €`).
- **AC-02.3**
  - Given des dates invalides (`date_fin <= date_debut`) ou un objet inexistant
  - When un emprunteur demande une estimation
  - Then l'API refuse avec `422 Unprocessable Entity` ou `404 Not Found`.

### US-03 — Figer le prix total sur la réservation (non-rétroactivité)
En tant qu'**emprunteur**, je veux que le `prix_total_fige` soit enregistré au moment de la réservation afin qu'une modification ultérieure des tarifs du propriétaire ne change jamais le montant d'une réservation déjà créée.

- **AC-03.1**
  - Given une réservation créée pour un objet avec `remise_3j_pct=20` (ex. `24.00 €` figés)
  - When le propriétaire augmente ensuite `tarif_jour` ou supprime la remise
  - Then la réservation existante conserve `prix_total_fige = 24.00` (et le détail figé).
- **AC-03.2**
  - Given une demande de réservation issue d'une **Recherche urgente** (Feature 4)
  - When le demandeur accepte la proposition
  - Then `ReservationService.create_reservation` calcule et fige aussi `prix_total_fige` avec les mêmes règles.

## 5. Hors périmètre
- Paliers de durée personnalisés arbitraires (ex. 5j, 14j, 30j) — on se limite aux paliers standards 3j, 7j et au forfait week-end.
- Codes promo ou coupons temporaires.
- Paiement en ligne réel.

## 6. Évaluation technique

### 6.1. Impacts par couche
| Couche | Impact |
|---|---|
| Base de données | Colonnes optionnelles sur `items` (`remise_3j_pct`, `remise_7j_pct`, `forfait_weekend`) et colonnes de snapshot sur `reservations` (`prix_total_fige`, `detail_tarification`). Nouvelle migration Alembic réversible. |
| Modèle métier | Fonction pure de calcul déterministe (`calculer_tarif_reservation`) facile à tester unitairement sur tous les cas limites. Appelée dans `ReservationService.create_reservation`. |
| API | Extension des schémas `Item` et `Reservation` ; nouvel endpoint `GET /items/{id}/estimation?date_debut=...&date_fin=...` pour la prévisualisation. |
| Autorisation | Configuration réservée au propriétaire (`owner_id`) ; estimation accessible aux utilisateurs authentifiés (ou publique selon l'existant catalogue). |
| Frontend | Champs tarifaires optionnels sur le formulaire d'item, encart d'estimation du prix et de la remise sur la fiche item/réservation. |

### 6.2. Risques
- **Données existantes :** les réservations déjà en base avant la migration n'auront pas de snapshot → colonnes `nullable=True` pour ne rien casser.
- **Cohérence financière :** arrondis monétaires à gérer en `Decimal` (2 décimales, `ROUND_HALF_UP`), jamais en `float`.

### 6.3. Taille estimée
**M** — évolution ciblée de `items` et `reservations`, fonction de calcul pure très testable, un endpoint d'estimation et un léger enrichissement des formulaires/vues.

## 7. Options et compromis
| Question | Option A | Option B | Décision et raison |
|---|---|---|---|
| Cumul forfait week-end et remise dégressive | Cumuler les deux remises | Appliquer automatiquement la règle la plus avantageuse (sans cumul) | **Option B retenue** : appliquer le prix le plus bas, sans cumul. |
| Stockage du prix sur les anciennes réservations | Backfill calculé à la migration | Colonnes `nullable=True` laissées à `NULL` pour l'historique | **Option B retenue** : conserver les colonnes à `NULL`, sans réécriture de l'historique. |
| Accès à l'estimation | Réservé aux utilisateurs authentifiés | Accessible aux visiteurs comme le catalogue | **Option B retenue** : l'estimation est publique. |
| Prix lors d'une prolongation | Recalculer avec les règles tarifaires | Conserver le snapshot initial jusqu'à la V2 | **Option B retenue** : le MVP ne recalcule pas le prix lors d'une prolongation. |
| Édition des règles dans le frontend | Ajouter une interface d'édition d'objet | Utiliser l'API propriétaire `PATCH /items/{item_id}` existante | **Option B retenue** : pas de nouvel écran d'édition dans le MVP. |

## 8. MVP et itérations suivantes
- **MVP :** US-01, US-02, US-03.
- **V2 :** prise en compte des tarifs dégressifs lors d'une prolongation de prêt.
- **Plus tard / backlog :** paliers personnalisables, tarifs saisonniers.

## 9. Questions ouvertes
- Aucune. L'estimation est publique, comme le catalogue.