# Plan d’implémentation — Tableau de bord personnel & historique financier

**Fiche** : `fiche.md`  
**Statut** : validé

## 1. Rappel du périmètre

- **User stories couvertes par ce plan :** US-01 à US-05.
- **Hors plan :** modification ou annulation depuis le tableau de bord, paiements et facturation réels, export PDF/XLSX, graphiques et prévisions, filtres complexes et mesure analytique détaillée.

## 2. Décisions retenues

- Reprendre les décisions de la fiche : taux d’occupation sur une fenêtre glissante de 30 jours ; compter les réservations actives ou terminées, exclure les annulées ; signaler un bilan incomplet si un montant figé manque ; regrouper les litiges avec les emprunts actifs avec un badge ; produire une seule ligne CSV par réservation avec une colonne `role`.
- La fenêtre d’occupation couvre les 30 jours calendaires jusqu’à aujourd’hui inclus. Les jours d’une réservation sont limités à l’intersection de ses dates avec cette fenêtre ; le taux est le nombre de jours occupés divisé par 30.
- Aucune migration : les données nécessaires existent déjà dans `item.py` et `reservation.py`. Les montants absents restent absents : ne pas les recalculer au tarif actuel.
- Ajouter deux lectures API protégées par `CurrentUser` :
  - `GET /compte/tableau-de-bord` pour les trois vues.
  - `GET /compte/historique.csv` pour l’export.
- Ajouter les pages frontend `GET /mon-compte` et `GET /mon-compte/historique.csv`. Le frontend transmet le jeton du cookie au backend et renvoie le contenu CSV comme téléchargement.
- Ne pas réutiliser `ReservationService.list_reservations` pour les données personnelles : créer des lectures dédiées qui appliquent les filtres d’appartenance directement en base. Les agrégations de prêteur sont bornées par l’identité du propriétaire ; celles d’emprunteur par celle de l’emprunteur. Aucun identifiant de compte fourni par le client ne détermine le périmètre.
- Le CSV contient une ligne par réservation dont l’utilisateur est prêteur ou emprunteur, tous statuts confondus. Prévoir des colonnes stables : identifiant, rôle, objet, dates, statut et montant figé disponible. Utiliser un nom de fichier fixe, un type de contenu CSV UTF-8 et neutraliser les cellules texte à risque avant l’échappement CSV.
- Le schéma d’authentification existant s’appuie sur `CurrentUser` dans `deps.py` ; un administrateur reçoit lui aussi uniquement ses données personnelles.

## 3. Étapes

À lancer depuis `seances/seance-6-dev-agentic/tp/projet-demo/`. Chaque étape correspond à un changement autonome, testable et relisible.

### Étape 1 — Ajouter les lectures personnelles et le calcul du tableau de bord

- **Objectif :** Préparer des données agrégées et des listes personnelles sans charger ni exposer les données d’autres comptes.
- **Fichiers touchés :**
  - `backend/app/repositories/compte.py` (nouveau).
  - `backend/app/services/compte.py` (nouveau).
  - `backend/app/schemas/compte.py` (nouveau).
  - `backend/tests/test_compte.py` (nouveau).
- **Changements :**
  - Implémenter les lectures des objets appartenant à l’utilisateur, de ses emprunts et des réservations terminées pertinentes pour son bilan.
  - Calculer en base les sommes de `prix_total_fige` séparément pour les revenus (réservations terminées des objets de l’utilisateur) et les dépenses (réservations terminées de l’utilisateur comme emprunteur). Appliquer le filtre d’appartenance à chaque agrégation avant le `SUM`.
  - Compter également les réservations terminées dont le montant figé est absent, avec les mêmes filtres d’appartenance, afin de signaler l’incomplétude sans supposer un montant.
  - Calculer les jours d’occupation sur la fenêtre définie ; exclure les réservations annulées et en litige. Une absence de jours occupés donne 0 %.
  - Préparer les catégories d’emprunts : actifs, passés, annulés ; inclure les litiges parmi les actifs tout en conservant leur statut pour le badge.
  - Retourner des montants en `Decimal` et des objets de réponse explicitement typés. Ne faire aucune requête globale suivie d’un filtrage en mémoire.
- **Tests à écrire :**
  - `test_ac_02_1_taux_occupation_sur_trente_jours` : taux calculé à partir des réservations actives et terminées, limité à la fenêtre.
  - `test_ac_02_2_reservations_annulees_exclues_occupation` : les annulations ne comptent pas comme jours occupés.
  - `test_ac_02_3_occupation_nulle_sans_division_par_zero` : 0 % pour un objet sans jour occupé.
  - `test_ac_04_1_sommes_separees_par_role` : revenus et dépenses calculés séparément sur les réservations terminées.
  - `test_ac_04_2_etats_non_termines_exclus_du_bilan` : actifs, annulés et litiges exclus.
  - `test_ac_04_4_montants_absents_signalent_bilan_incomplet` : montant absent non estimé au tarif actuel.
- **Critères d’acceptation couverts :** règles métier préparatoires pour AC-02.1 à AC-02.3 et AC-04.1 à AC-04.4 ; les contrats complets seront vérifiés via l’API à l’étape 2.
- **Vérification :** `docker compose run --rm backend pytest -q tests/test_compte.py`

### Étape 2 — Exposer l’API du tableau de bord

- **Objectif :** Rendre les trois vues disponibles au seul utilisateur authentifié, avec un état vide valide.
- **Fichiers touchés :**
  - `backend/app/routers/compte.py` (nouveau).
  - `main.py` (inclure le nouveau routeur).
  - `backend/app/schemas/compte.py`.
  - `backend/tests/test_compte.py`.
- **Changements :**
  - Implémenter `GET /compte/tableau-de-bord` avec `CurrentUser` et le service de l’étape 1. Ne pas accepter de paramètre `user_id` ou équivalent.
  - Renvoyer les sections objets prêtés, emprunts et bilan dans une réponse typée. Le taux d’occupation et les totaux valent zéro lorsque les données correspondantes sont absentes.
  - Pour les litiges, conserver le statut dans les données et les présenter dans la catégorie active afin que le frontend puisse afficher le badge.
  - Ne pas utiliser la liste générique des réservations comme source des lectures personnelles.
- **Tests à écrire :**
  - `test_ac_01_1_dashboard_retourne_les_trois_vues`.
  - `test_ac_01_2_dashboard_refuse_utilisateur_non_authentifie`.
  - `test_ac_01_3_dashboard_ignore_une_demande_de_donnees_tierces` : vérifier que les données restent celles du compte courant, même si un identifiant tiers est fourni.
  - `test_ac_01_4_dashboard_vide_retourne_listes_vides_et_totaux_zero`.
  - `test_ac_02_4_dashboard_ne_retourne_pas_les_objets_d_autrui`.
  - `test_ac_03_1_emprunts_classes_et_litiges_badges`.
  - `test_ac_03_2_emprunts_vides`.
  - `test_ac_03_3_emprunts_isoles_par_emprunteur`.
  - `test_ac_04_3_bilan_vide_retourne_zero`.
  - `test_ac_04_5_bilan_isole_par_compte_et_admin`.
- **Critères d’acceptation couverts :** AC-01.1 à AC-01.4, AC-02.1 à AC-02.4, AC-03.1 à AC-03.3, AC-04.1 à AC-04.5.
- **Vérification :** `docker compose run --rm backend pytest -q tests/test_compte.py`

### Étape 3 — Créer l’export CSV personnel sécurisé

- **Objectif :** Produire un fichier valide et sûr contenant uniquement les réservations de l’utilisateur.
- **Fichiers touchés :**
  - `backend/app/repositories/compte.py`.
  - `backend/app/services/compte.py`.
  - `backend/app/routers/compte.py`.
  - `backend/tests/test_compte.py`.
- **Changements :**
  - Ajouter une lecture d’historique filtrée directement par emprunteur courant ou propriétaire de l’objet ; utiliser une condition de rôle pour produire une seule ligne par réservation.
  - Inclure les réservations de tous statuts, y compris annulées et en litige. Une réservation terminée sans montant figé conserve une cellule de montant vide.
  - Générer les colonnes d’en-tête même si aucune réservation n’est trouvée.
  - Échapper les champs selon la syntaxe CSV et neutraliser toute cellule texte commençant par `=`, `+`, `-`, `@`, tabulation ou retour chariot. Ne pas considérer le quoting CSV comme une protection contre les formules.
  - Renvoyer un téléchargement avec `Content-Type: text/csv; charset=utf-8` et un `Content-Disposition` utilisant un nom de fichier fixe et sûr.
- **Tests à écrire :**
  - `test_ac_01_3_historique_csv_isole_par_compte`.
  - `test_ac_05_1_csv_inclut_roles_et_une_ligne_par_reservation`.
  - `test_ac_05_2_csv_vide_contient_uniquement_entetes`.
  - `test_ac_05_3_csv_neutralise_les_prefixes_de_formule` : cas paramétrés pour chacun des six préfixes.
  - `test_ac_05_4_export_refuse_visiteur_et_ne_permet_pas_export_tiers`.
  - `test_export_csv_retourne_type_et_nom_de_fichier_attendus`.
- **Critères d’acceptation couverts :** AC-01.3, AC-05.1 à AC-05.4.
- **Vérification :** `docker compose run --rm backend pytest -q tests/test_compte.py -k "csv or export"`

### Étape 4 — Ajouter les pages frontend et l’action de téléchargement

- **Objectif :** Permettre à l’utilisateur de consulter les trois vues et de télécharger son historique depuis l’application.
- **Fichiers touchés :**
  - `api_client.py`.
  - `frontend/app/routers/compte.py` (nouveau).
  - `main.py` (inclure le routeur).
  - `base.html` (lien « Mon compte » pour les utilisateurs connectés).
  - `frontend/app/templates/compte/dashboard.html` (nouveau).
  - `frontend/tests/test_compte_ui.py` (nouveau).
- **Changements :**
  - Ajouter au client API un appel authentifié pour les données du tableau de bord et un appel de téléchargement qui préserve les octets et les en-têtes utiles du CSV. Le traitement des erreurs doit rester explicite et cohérent avec `ApiError`.
  - Ajouter la page `GET /mon-compte`. Sans jeton, rediriger vers la connexion avec le chemin de retour ; laisser le traitement existant de l’erreur 401 s’appliquer aux jetons invalides.
  - Présenter les objets avec leur taux d’occupation, les emprunts classés et les statuts de litige, puis les revenus/dépenses avec un avertissement si le bilan est incomplet.
  - Afficher des états vides explicites et zéro pour les totaux absents. Utiliser un libellé de rôle dans le CSV pour distinguer prêteur et emprunteur.
  - Ajouter l’action de téléchargement. Transmettre uniquement le contenu et les en-têtes attendus, sans exposer de jeton ni d’identité tierce dans le navigateur.
- **Tests à écrire :**
  - `test_ac_01_1_page_mon_compte_affiche_trois_vues`.
  - `test_ac_01_2_visiteur_redirige_vers_connexion`.
  - `test_ac_01_4_page_vide_affiche_etats_vides_et_zero`.
  - `test_ac_02_1_page_affiche_objets_et_taux`.
  - `test_ac_03_1_page_affiche_categories_et_badge_litige`.
  - `test_ac_04_4_page_signale_bilan_incomplet`.
  - `test_ac_05_4_action_csv_transmet_jeton_et_retourne_fichier`.
- **Critères d’acceptation couverts :** compléments frontend pour AC-01.1, AC-01.2, AC-01.4, AC-02.1, AC-03.1, AC-04.4 et AC-05.4.
- **Vérification :** `docker compose run --rm frontend pytest -q tests/test_compte_ui.py`

## 4. Traçabilité critères → tests

| Critère | Test | Étape |
|---|---|---:|
| AC-01.1 | `test_ac_01_1_dashboard_retourne_les_trois_vues`; `test_ac_01_1_page_mon_compte_affiche_trois_vues` | 2, 4 |
| AC-01.2 | `test_ac_01_2_dashboard_refuse_utilisateur_non_authentifie`; `test_ac_01_2_visiteur_redirige_vers_connexion` | 2, 4 |
| AC-01.3 | `test_ac_01_3_dashboard_ignore_une_demande_de_donnees_tierces`; `test_ac_01_3_historique_csv_isole_par_compte` | 2, 3 |
| AC-01.4 | `test_ac_01_4_dashboard_vide_retourne_listes_vides_et_totaux_zero`; `test_ac_01_4_page_vide_affiche_etats_vides_et_zero` | 2, 4 |
| AC-02.1 | `test_ac_02_1_taux_occupation_sur_trente_jours`; `test_ac_02_1_page_affiche_objets_et_taux` | 1, 4 |
| AC-02.2 | `test_ac_02_2_reservations_annulees_exclues_occupation` | 1 |
| AC-02.3 | `test_ac_02_3_occupation_nulle_sans_division_par_zero` | 1 |
| AC-02.4 | `test_ac_02_4_dashboard_ne_retourne_pas_les_objets_d_autrui` | 2 |
| AC-03.1 | `test_ac_03_1_emprunts_classes_et_litiges_badges`; `test_ac_03_1_page_affiche_categories_et_badge_litige` | 2, 4 |
| AC-03.2 | `test_ac_03_2_emprunts_vides` | 2 |
| AC-03.3 | `test_ac_03_3_emprunts_isoles_par_emprunteur` | 2 |
| AC-04.1 | `test_ac_04_1_sommes_separees_par_role` | 1 |
| AC-04.2 | `test_ac_04_2_etats_non_termines_exclus_du_bilan` | 1 |
| AC-04.3 | `test_ac_04_3_bilan_vide_retourne_zero` | 2 |
| AC-04.4 | `test_ac_04_4_montants_absents_signalent_bilan_incomplet`; `test_ac_04_4_page_signale_bilan_incomplet` | 1, 4 |
| AC-04.5 | `test_ac_04_5_bilan_isole_par_compte_et_admin` | 2 |
| AC-05.1 | `test_ac_05_1_csv_inclut_roles_et_une_ligne_par_reservation` | 3 |
| AC-05.2 | `test_ac_05_2_csv_vide_contient_uniquement_entetes` | 3 |
| AC-05.3 | `test_ac_05_3_csv_neutralise_les_prefixes_de_formule` | 3 |
| AC-05.4 | `test_ac_05_4_export_refuse_visiteur_et_ne_permet_pas_export_tiers`; `test_ac_05_4_action_csv_transmet_jeton_et_retourne_fichier` | 3, 4 |

## 5. Migration et retour arrière

- **Migration :** aucune ; aucune table ni colonne nouvelle n’est requise. Les données existantes, y compris les montants figés absents, ne sont pas modifiées.
- **Retour arrière :** retirer les deux routes frontend et backend, le lien de navigation, les schémas, repositories et services ajoutés. Aucune restauration de données n’est nécessaire.
- Ne pas réutiliser les lectures génériques de réservations pour remplacer les requêtes personnelles dédiées ; les contrôles d’appartenance restent indispensables au tableau de bord et au CSV.

## 6. Recette manuelle

1. Créer plusieurs objets pour Alice, puis des réservations d’Alice comme emprunteuse et comme propriétaire des objets. Vérifier que les trois vues apparaissent dans « Mon compte ».
2. Préparer des réservations terminées, actives, annulées et en litige sur les 30 derniers jours. Vérifier que seules les actives et terminées contribuent au taux d’occupation et que le litige apparaît avec un badge dans les emprunts actifs.
3. Vérifier les revenus et dépenses : seuls les montants figés des réservations terminées sont additionnés séparément. Créer une réservation terminée sans montant figé et vérifier que le bilan est signalé incomplet, sans estimation au tarif courant.
4. Essayer avec Bob puis avec un compte administrateur : chacun ne doit voir que ses propres objets, réservations, totaux et export.
5. Pour un utilisateur sans objet ni réservation, vérifier les états vides, les totaux à zéro et un taux de 0 % sans erreur.
6. Télécharger le CSV avec des réservations des deux rôles ; vérifier une ligne par réservation, la colonne de rôle, les états, les en-têtes et le nom de fichier.
7. Utiliser un titre d’objet commençant par chacun des préfixes `=`, `+`, `-`, `@`, tabulation et retour chariot ; vérifier que le CSV neutralise ces valeurs.
8. En visiteur, accéder à la page et tenter le téléchargement : vérifier l’invitation à se connecter. Tenter de fournir un identifiant de tiers et confirmer qu’aucune donnée tierce n’est renvoyée.
