# Défauts détectés

## Bloquant
Aucun.

## À améliorer
- Aucun défaut bloquant identifié.

## Suggestion
- `backend/app/schemas/reservation.py:14` — `ReservationCreate` ignore les champs JSON inconnus par défaut. Malgré le recalcul côté service, il serait plus explicite d’ajouter `ConfigDict(extra="forbid")` pour empêcher techniquement l’envoi de `prix_total_fige` ou `detail_tarification`.
- `backend/app/services/reservation.py:76` — Le détail contient `forfait_weekend_configure` et `forfait_weekend_retenu`, mais pas un champ explicite `montant_forfait`. Ajouter ce champ rendrait le snapshot plus autonome et conforme pleinement au plan.
- `backend/tests/test_items.py:112` — Les tests couvrent les mises à jour partielles invalides d’un palier 7, mais pas explicitement la modification partielle du palier 3 entraînant une remise 3 supérieure à la remise 7 existante.

# Points vérifiés conformes

- **Migration** : `e5b7c9a1d3f0` est chaînée à `511b940c79e6`, est seule tête Alembic, puis upgrade/downgrade/upgrade passe correctement.
- Les contraintes SQL sont nommées, réversibles et compatibles avec `NULL`.
- Les validations Pydantic couvrent les remises hors limites, le forfait négatif/nul et l’ordre des paliers.
- `ItemService.update_item` fusionne correctement les champs `PATCH` avec les valeurs existantes avant validation.
- Le calcul utilise `Decimal` et `ROUND_HALF_UP`.
- Le forfait est appliqué uniquement du vendredi au lundi sur exactement trois jours, sans cumul.
- En cas d’égalité forfait/dégrésif, le dégressif reste retenu grâce à la comparaison strictement inférieure.
- `ReservationService.create_reservation` calcule et figé le montant et le détail.
- `DemandeUrgenteService.accept_proposition` passe par `ReservationService.create_reservation`.
- Les réservations historiques à snapshot `NULL` restent valides et sont gérées sans recalcul.
- `ApiClient` ne conserve aucun jeton utilisateur comme état d’instance.
- Les templates n’effectuent aucun calcul métier.
- Les erreurs `422` d’estimation sont affichées proprement dans le frontend.
- Les suites passent : **220 tests backend** et **3 tests frontend ciblés**.
- Les modifications supplémentaires de `test_passations.py` sont liées à la signature étendue du repository de réservations.

# Avis

**Approuvé avec réserves**