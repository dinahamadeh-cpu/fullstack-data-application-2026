# Plan d’implémentation — Catégories, tags et recherche avancée multicritères

**Fiche** : [fiche.md](fiche.md)  
**Statut** : brouillon

## 1. Rappel du périmètre

- **User stories couvertes par ce plan** : US-01, US-02 et US-03.
- **Hors plan** : recherche floue ou sémantique, filtre dédié par tag, hiérarchie de catégories, géolocalisation, recherches sauvegardées et alertes.

## 2. Décisions retenues

- Les quatre catégories initiales (`Bricolage`, `Audiovisuel`, `Camping`, `Électronique`) sont préchargées; les admins peuvent ensuite les gérer.
- La suppression d’une catégorie détache les annonces concernées, sans les supprimer.
- Les tags sont stockés séparément et associés aux annonces. Ils sont nettoyés, passés en minuscules et dédoublonnés; une annonce accepte au plus 10 tags. Une limite technique de 50 caractères par tag sera appliquée.
- La disponibilité utilise des intervalles **semi-ouverts** : une réservation est chevauchante si son début précède la fin de la recherche et si sa fin suit le début de la recherche. Deux périodes contiguës sont donc permises. Seules les réservations `active` excluent un objet; le filtre sera exprimé par `NOT EXISTS`.
- Chaque utilisateur reçoit le rôle `member` par défaut. Pour le MVP, le rôle admin est attribué manuellement à un compte existant via une opération contrôlée en base; aucun écran de gestion des admins n’est prévu. Le rôle est lu depuis la base à chaque requête, pas depuis le jeton.
- Les annonces peuvent ne pas avoir de catégorie. L’absence de catégorie est distincte d’un nom vide : le refus d’un nom vide s’applique à la création ou au renommage d’une catégorie par un admin, comme confirmé.
- **À corriger dans la fiche avant l’implémentation** : l’option de chevauchement décrit encore la règle inclusive. La décision retenue est semi-ouverte. AC-03.4 doit également préciser que le nom vide relève de la gestion des catégories, pas de l’enregistrement d’une annonce.
- Les routes backend retenues sont `GET /categories`, `POST /categories`, `PATCH /categories/{id}`, `DELETE /categories/{id}`. Le catalogue conserve ses filtres existants et ajoute catégorie, prix, dates et tri. Le tri proposé utilise `prix_croissant`, `prix_decroissant` et `plus_recent`; sans tri demandé, l’ordre existant est conservé.
- Pour une modification d’annonce, un champ omis ne change pas la valeur existante; `categorie_id: null` retire la catégorie et une liste de tags vide retire les tags. L’interface de modification utilisera `/items/{id}/modifier`; la gestion des catégories sera accessible via `/admin/categories`.

## 3. Étapes

### Étape 1 — Ajouter le rôle utilisateur et le provisionnement admin

- **Objectif** : distinguer les membres des admins sans modifier les comptes existants ni ajouter de mécanisme de promotion dans l’application.
- **Fichiers touchés** :
  - `backend/app/models/user.py`
  - `backend/app/schemas/user.py`
  - `backend/alembic/versions/<revision>_add_user_role.py`
  - `backend/tests/conftest.py`
  - `backend/tests/test_auth_permissions.py`
  - `docs/features/tags/administration.md`
- **Changements** :
  - Ajouter un rôle `member` par défaut et contraindre les valeurs autorisées à `member` et `admin`.
  - Exposer le rôle dans la réponse de l’utilisateur connecté.
  - Ajouter une fixture admin pour les tests; les fixtures utilisateur existantes restent membres.
  - Documenter la promotion manuelle d’un compte existant : l’opération doit cibler un compte identifié sans ambiguïté et vérifier qu’une seule ligne est modifiée. Ne pas stocker de secret dans la documentation.
- **Tests à écrire** :
  - `test_role_utilisateur_par_defaut_member` : un compte créé sans rôle reçoit `member`.
  - `test_role_admin_expose_dans_profil_connecte` : le profil connecté expose le rôle enregistré.
  - `test_role_invalide_refuse` : une valeur hors de la liste des rôles est refusée par la contrainte.
- **Critères d’acceptation couverts** : prérequis d’autorisation des AC-02.1 et AC-02.2.
- **Vérification** :
  ```bash
  docker compose run --rm backend alembic upgrade head
  docker compose run --rm backend pytest tests/test_auth_permissions.py
  ```

### Étape 2 — Ajouter les modèles et les migrations du catalogue

- **Objectif** : persister les catégories, tags et associations tout en laissant les annonces existantes consultables.
- **Fichiers touchés** :
  - `backend/app/models/category.py`
  - `backend/app/models/tag.py`
  - `backend/app/models/item.py`
  - `backend/app/models/__init__.py`
  - `backend/alembic/versions/<revision>_add_categories_and_tags.py`
  - `backend/tests/test_catalog_models.py`
- **Changements** :
  - Ajouter les catégories avec un nom affiché et une valeur normalisée unique, afin de comparer sans tenir compte de la casse ou des espaces superflus.
  - Ajouter les tags normalisés et leur association aux annonces, avec unicité des associations.
  - Ajouter une catégorie nullable aux annonces; sa suppression détache les annonces.
  - Précharger les quatre catégories décidées.
  - Ne pas modifier les données existantes des annonces : leur catégorie reste vide et elles n’ont aucun tag par défaut.
  - Réviser la migration jusqu’à la tête actuelle (`8cdccf97b8ed`) et écrire son `downgrade`.
- **Tests à écrire** :
  - `test_migration_categories_tags_preserve_items_existants` : les annonces existantes restent présentes après migration.
  - `test_categories_initiales_prechargees` : les quatre catégories attendues sont disponibles après migration.
  - `test_association_tags_unique_par_annonce` : une même association ne peut pas être dupliquée.
- **Critères d’acceptation couverts** : fondation des AC-02.1, AC-03.1 et AC-03.2.
- **Vérification** :
  ```bash
  docker compose run --rm backend alembic upgrade head
  docker compose run --rm backend pytest tests/test_catalog_models.py
  ```

### Étape 3 — Créer la gestion backend des catégories

- **Objectif** : permettre la consultation publique des catégories et réserver leur modification aux admins.
- **Fichiers touchés** :
  - `backend/app/api/deps.py`
  - `backend/app/schemas/category.py`
  - `backend/app/repositories/category.py`
  - `backend/app/services/category.py`
  - `backend/app/routers/categories.py`
  - `backend/app/main.py`
  - `backend/tests/conftest.py`
  - `backend/tests/test_categories.py`
- **Changements** :
  - Ajouter la consultation publique et les opérations de création, renommage et suppression.
  - Vérifier le rôle admin côté service/API pour chaque opération d’écriture; ne pas se fier à l’interface ou à des données envoyées par le client.
  - Normaliser les noms avant enregistrement; refuser un nom vide ou un doublon normalisé.
  - Faire de la suppression d’une catégorie utilisée un détachement des annonces.
- **Tests à écrire** :
  - `test_ac_02_1_admin_gere_categories` : un admin crée, renomme et supprime une catégorie; une annonce associée reste présente sans catégorie.
  - `test_ac_02_2_refuse_visiteur_et_membre` : un visiteur et un membre ne peuvent pas gérer les catégories.
  - `test_ac_02_3_refuse_doublon_normalise` : un doublon après normalisation est refusé.
  - `test_ac_02_4_refuse_nom_vide_et_categorie_absente` : noms vides et opérations sur une catégorie absente sont refusés.
- **Critères d’acceptation couverts** : AC-02.1 à AC-02.4.
- **Vérification** :
  ```bash
  docker compose run --rm backend pytest tests/test_categories.py
  ```

### Étape 4 — Ajouter catégorie et tags aux annonces backend

- **Objectif** : permettre au propriétaire d’associer une catégorie facultative et des tags à son annonce.
- **Fichiers touchés** :
  - `backend/app/schemas/item.py`
  - `backend/app/repositories/item.py`
  - `backend/app/services/item.py`
  - `backend/app/routers/items.py`
  - `backend/app/schemas/category.py`
  - `backend/tests/test_items.py`
- **Changements** :
  - Accepter une catégorie facultative et une liste de tags dans les créations et modifications d’annonce.
  - Normaliser les tags, supprimer les doublons après normalisation, refuser plus de 10 tags distincts et les tags de plus de 50 caractères.
  - Refuser une catégorie qui n’existe pas.
  - Sur une modification, remplacer les tags seulement si le champ est fourni; une liste vide les retire tous.
  - Retourner les catégories et tags de l’annonce dans sa représentation de lecture.
  - Conserver la vérification de propriété déjà présente pour les modifications.
- **Tests à écrire** :
  - `test_ac_03_1_associe_categorie_facultative_et_tags` : création et modification acceptent une catégorie existante ou aucune, avec jusqu’à 10 tags.
  - `test_ac_03_2_normalise_et_dedoublonne_tags` : casse et espaces superflus ne créent pas de tags distincts.
  - `test_ac_03_3_refuse_modification_par_un_tiers` : un non-propriétaire ne peut pas modifier la catégorie ni les tags.
  - `test_ac_03_4_refuse_categorie_absente_ou_trop_de_tags` : catégorie absente ou plus de 10 tags invalide l’enregistrement.
- **Critères d’acceptation couverts** : AC-03.1 à AC-03.4. Le refus du nom de catégorie vide est couvert par AC-02.4, conformément à la clarification.
- **Vérification** :
  ```bash
  docker compose run --rm backend pytest tests/test_items.py
  ```

### Étape 5 — Étendre la recherche backend

- **Objectif** : retourner les annonces correspondant à tous les critères fournis, avec une disponibilité calculée sur la période.
- **Fichiers touchés** :
  - `backend/app/schemas/item.py`
  - `backend/app/repositories/item.py`
  - `backend/app/services/item.py`
  - `backend/app/routers/items.py`
  - `backend/tests/test_item_search.py`
- **Changements** :
  - Ajouter catégorie, prix minimal/maximal, dates et tri autorisé à la recherche existante; conserver pagination, recherche actuelle et filtres déjà utilisés.
  - Valider les prix non négatifs, l’ordre des bornes, la présence conjointe des deux dates et une période strictement positive.
  - Refuser une catégorie inconnue et un tri hors liste.
  - Chercher le mot-clé sans distinction de casse dans le titre, la description et les tags, sans recherche floue.
  - Combiner les filtres par intersection.
  - Quand les deux dates sont fournies, exclure par `NOT EXISTS` les annonces ayant une réservation `active` dont les dates chevauchent la demande selon la règle semi-ouverte.
  - Conserver l’ordre existant en l’absence de tri explicite; appliquer le tri choisi et un ordre secondaire stable en cas d’égalité.
- **Tests à écrire** :
  - `test_ac_01_1_combine_filtres_et_tri` : la combinaison catégorie/prix/dates/mot-clé produit les résultats attendus et le tri demandé.
  - `test_ac_01_2_recherche_titre_description_et_tags` : une correspondance dans la description ou les tags suffit.
  - `test_ac_01_3_exclut_reservation_active_chevauchante` : un chevauchement actif exclut; les périodes contiguës et les réservations non actives ne bloquent pas.
  - `test_ac_01_4_refuse_filtres_invalides` : prix négatif ou inversé, date seule, période invalide et tri inconnu sont refusés.
  - `test_ac_01_5_refuse_categorie_inexistante` : une catégorie absente ne devient pas silencieusement une recherche vide.
  - `test_ac_01_6_retourne_liste_vide_sans_correspondance` : une recherche valide sans résultat renvoie une liste vide.
- **Critères d’acceptation couverts** : AC-01.1 à AC-01.6.
- **Vérification** :
  ```bash
  docker compose run --rm backend pytest tests/test_item_search.py
  ```

### Étape 6 — Ajouter les filtres au catalogue frontend

- **Objectif** : rendre les critères de recherche accessibles aux visiteurs et afficher résultats, erreurs et absence de résultats.
- **Fichiers touchés** :
  - `frontend/app/api_client.py`
  - `frontend/app/routers/items.py`
  - `frontend/app/templates/items/list.html`
  - `frontend/tests/test_items_search_ui.py`
- **Changements** :
  - Étendre le client API pour transmettre les critères et récupérer les catégories.
  - Ajouter au catalogue le formulaire de filtres et les options de tri.
  - Conserver les valeurs soumises dans la page et afficher les erreurs de validation retournées par l’API.
  - Distinguer une liste vide après une recherche valide d’une erreur de recherche.
- **Tests à écrire** :
  - `test_ac_01_1_formulaire_transmet_filtres_et_tri` : les critères soumis sont envoyés ensemble au client API.
  - `test_ac_01_4_affiche_erreur_de_validation` : une recherche invalide affiche une erreur compréhensible.
  - `test_ac_01_6_affiche_etat_sans_resultat` : l’utilisateur voit l’état sans résultat après une recherche valide.
- **Critères d’acceptation couverts** : parcours interface des AC-01.1, AC-01.4 et AC-01.6.
- **Vérification** :
  ```bash
  docker compose run --rm frontend pytest tests/test_items_search_ui.py
  ```

### Étape 7 — Ajouter catégorie et tags aux formulaires et fiches objet

- **Objectif** : permettre au propriétaire de gérer les étiquettes de son annonce et les rendre visibles aux visiteurs.
- **Fichiers touchés** :
  - `frontend/app/api_client.py`
  - `frontend/app/routers/items.py`
  - `frontend/app/templates/items/form.html`
  - `frontend/app/templates/items/detail.html`
  - `frontend/tests/test_items_form_ui.py`
- **Changements** :
  - Ajouter au formulaire de création la catégorie facultative et la saisie des tags séparés par des virgules.
  - Ajouter un parcours de modification d’annonce, absent actuellement du frontend, réservé au propriétaire.
  - Préserver les données saisies et afficher les erreurs de refus ou de validation.
  - Afficher la catégorie et les tags sur la fiche objet.
- **Tests à écrire** :
  - `test_ac_03_1_affiche_tags_et_categorie` : les valeurs enregistrées apparaissent sur la fiche et dans le formulaire propriétaire.
  - `test_ac_03_2_formulaire_transmet_tags_saisis` : le formulaire transmet les tags saisis pour normalisation backend.
  - `test_ac_03_3_refus_modification_tiers_visible` : l’interface n’autorise pas un tiers à modifier l’annonce et restitue le refus backend.
- **Critères d’acceptation couverts** : parcours interface des AC-03.1 à AC-03.3.
- **Vérification** :
  ```bash
  docker compose run --rm frontend pytest tests/test_items_form_ui.py
  ```

### Étape 8 — Ajouter l’interface d’administration des catégories

- **Objectif** : donner aux admins les actions de gestion des catégories sans affaiblir les contrôles côté API.
- **Fichiers touchés** :
  - `frontend/app/main.py`
  - `frontend/app/api_client.py`
  - `frontend/app/routers/categories.py`
  - `frontend/app/templates/base.html`
  - `frontend/app/templates/categories/list.html`
  - `frontend/tests/test_categories_ui.py`
- **Changements** :
  - Ajouter une page `/admin/categories` pour créer, renommer et supprimer une catégorie.
  - Afficher le lien d’administration uniquement aux utilisateurs dont le rôle chargé depuis le profil est `admin`; l’API reste la source d’autorisation.
  - Présenter les quatre catégories préchargées et les erreurs de doublon ou de nom vide.
  - Après suppression d’une catégorie utilisée, laisser l’annonce intacte et sans catégorie.
- **Tests à écrire** :
  - `test_ac_02_1_admin_gere_categories_ui` : un admin voit la liste et peut effectuer les actions.
  - `test_ac_02_2_membre_ne_peut_pas_gerer_categories_ui` : un membre ne voit pas les actions admin; une tentative directe reste refusée par le backend.
- **Critères d’acceptation couverts** : parcours interface des AC-02.1 et AC-02.2.
- **Vérification** :
  ```bash
  docker compose run --rm frontend pytest tests/test_categories_ui.py
  docker compose run --rm backend pytest
  ```

## 4. Traçabilité critères → tests

| Critère | Test | Étape |
|---|---|---:|
| AC-01.1 | `test_ac_01_1_combine_filtres_et_tri`; `test_ac_01_1_formulaire_transmet_filtres_et_tri` | 5, 6 |
| AC-01.2 | `test_ac_01_2_recherche_titre_description_et_tags` | 5 |
| AC-01.3 | `test_ac_01_3_exclut_reservation_active_chevauchante` | 5 |
| AC-01.4 | `test_ac_01_4_refuse_filtres_invalides`; `test_ac_01_4_affiche_erreur_de_validation` | 5, 6 |
| AC-01.5 | `test_ac_01_5_refuse_categorie_inexistante` | 5 |
| AC-01.6 | `test_ac_01_6_retourne_liste_vide_sans_correspondance`; `test_ac_01_6_affiche_etat_sans_resultat` | 5, 6 |
| AC-02.1 | `test_ac_02_1_admin_gere_categories`; `test_ac_02_1_admin_gere_categories_ui` | 3, 8 |
| AC-02.2 | `test_ac_02_2_refuse_visiteur_et_membre`; `test_ac_02_2_membre_ne_peut_pas_gerer_categories_ui` | 3, 8 |
| AC-02.3 | `test_ac_02_3_refuse_doublon_normalise` | 3 |
| AC-02.4 | `test_ac_02_4_refuse_nom_vide_et_categorie_absente` | 3 |
| AC-03.1 | `test_ac_03_1_associe_categorie_facultative_et_tags`; `test_ac_03_1_affiche_tags_et_categorie` | 4, 7 |
| AC-03.2 | `test_ac_03_2_normalise_et_dedoublonne_tags`; `test_ac_03_2_formulaire_transmet_tags_saisis` | 4, 7 |
| AC-03.3 | `test_ac_03_3_refuse_modification_par_un_tiers`; `test_ac_03_3_refus_modification_tiers_visible` | 4, 7 |
| AC-03.4 | `test_ac_03_4_refuse_categorie_absente_ou_trop_de_tags`; `test_ac_02_4_refuse_nom_vide_et_categorie_absente` | 3, 4 |

## 5. Migration et retour arrière

- Deux migrations réversibles sont prévues : ajout du rôle utilisateur, puis ajout des catégories/tags et des associations. Les nouvelles colonnes et données doivent être ajoutées sans supprimer ni modifier les annonces existantes.
- Pour tester le retour arrière, utiliser une base jetable : appliquer les migrations, revenir avant les deux migrations de la feature, puis les réappliquer. Ne pas vérifier le `downgrade` sur une base contenant des données à conserver.
- Le retour arrière supprime les rôles attribués, les catégories, les tags et leurs associations; les données créées pour la feature seront perdues. Les annonces préexistantes restent présentes, mais leur éventuelle association à une catégorie disparaît avec la migration.
- Après déploiement, sauvegarder la base avant un éventuel `downgrade`. Aucun retour arrière ne doit supprimer les tables ou données préexistantes des utilisateurs, annonces ou réservations.

## 6. Recette manuelle

1. Créer un compte membre, le promouvoir en admin par la procédure contrôlée documentée, puis se connecter.
2. Vérifier que les quatre catégories initiales sont proposées; créer une catégorie, la renommer et la supprimer.
3. Associer une catégorie à une annonce, supprimer cette catégorie et vérifier que l’annonce existe toujours sans catégorie.
4. Se connecter comme membre et comme visiteur; vérifier que la gestion des catégories leur est refusée.
5. Créer une annonce avec catégorie et tags séparés par des virgules, dont deux tags ne diffèrent que par la casse. Vérifier leur normalisation et leur affichage sur la fiche.
6. Modifier l’annonce comme propriétaire; vérifier qu’un autre membre ne peut pas modifier sa catégorie ou ses tags.
7. Rechercher avec plusieurs critères et chaque tri autorisé. Vérifier les correspondances dans le titre, la description et les tags.
8. Créer une réservation active chevauchant la période recherchée; vérifier que l’annonce est exclue. Vérifier aussi qu’une réservation contiguë selon la convention semi-ouverte ne l’exclut pas.
9. Tester prix négatifs ou inversés, date seule, période invalide, tri inconnu et catégorie inexistante; vérifier que chaque erreur est visible.
10. Lancer une recherche valide sans résultat; vérifier que la page indique clairement l’absence de résultats.