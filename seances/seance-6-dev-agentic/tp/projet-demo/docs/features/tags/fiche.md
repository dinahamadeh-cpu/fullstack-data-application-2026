# Fiche feature — Catégories, tags et recherche avancée multicritères

> Copiez ce fichier dans `docs/features/<nom-feature>/fiche.md`. Les sections 1 à 5 décrivent le
> **quoi** et le **pourquoi** ; les sections 6 à 8 le **coût** et les **décisions**. Rien sur le
> **comment** détaillé : c'est le rôle du plan d'implémentation.

**Statut** : validé
**Auteurs** :
**Date** : 2026-12-19

## 1. Le problème

La liste des objets de GearShare affiche aujourd'hui le catalogue sans filtres assez précis. À
mesure que les annonces augmentent, un utilisateur doit parcourir de nombreux objets pour trouver
un matériel correspondant à son besoin, son budget et ses dates. Il risque de ne pas trouver une
annonce pertinente et d'abandonner.

Le signal de départ est ce parcours manuel dans le catalogue. La fonctionnalité devra permettre
de mesurer si les utilisateurs trouvent plus vite un objet pertinent et poursuivent vers sa fiche
puis vers une demande de réservation.

## 2. L'hypothèse et la métrique

> *Si nous structurons les annonces avec des catégories et des tags et permettons de combiner les
> filtres de recherche, alors les visiteurs et emprunteurs trouveront plus rapidement un objet
> adapté et seront plus susceptibles de consulter sa fiche et de demander une réservation.*

- **Métrique** : part des sessions de recherche qui aboutissent à la consultation d'une fiche
  objet pertinente puis à une demande de réservation. En complément, mesurer le temps moyen entre
  l'arrivée sur le catalogue et le clic sur un objet.

## 3. Les utilisateurs concernés

- **Visiteur non connecté et emprunteur connecté** : cherchent un objet par mot-clé, catégorie,
  prix et disponibilité, puis consultent les annonces correspondantes.
- **Prêteur (propriétaire d'un objet)** : associe une catégorie et des tags à son annonce pour la
  rendre plus facile à trouver.
- **Administrateur** : maintient la liste des catégories proposées aux prêteurs et aux personnes
  qui recherchent un objet.

## 4. User stories et critères d'acceptation

Format des stories : *En tant que [rôle], je veux [action] afin de [bénéfice].*
Format des critères : *Given / When / Then*, observables de l'extérieur. **Incluez les cas de
refus** (non connecté, pas le droit, ressource absente, doublon, donnée invalide).

### US-01 — Rechercher et filtrer le catalogue

En tant que **visiteur ou emprunteur**, je veux combiner des critères de recherche afin de trouver
un objet adapté à mon besoin, mon budget et mes dates sans parcourir tout le catalogue.

```text
AC-01.1  Given des annonces correspondant à plusieurs critères
         When  un utilisateur combine un mot-clé, une catégorie, un prix minimal ou maximal,
               une plage de dates et un tri autorisé
         Then  seuls les objets correspondant à l'ensemble des critères sont affichés, dans
               l'ordre demandé

AC-01.2  Given une annonce dont le titre, la description ou les tags contiennent le mot-clé
         When  un utilisateur recherche ce mot-clé
         Then  l'annonce apparaît dans les résultats, même si le mot-clé ne figure pas dans
               son titre

AC-01.3  Given un objet ayant une réservation active qui chevauche la plage demandée
         When  un utilisateur filtre le catalogue par disponibilité sur cette plage
         Then  l'objet n'apparaît pas dans les résultats

AC-01.4  Given un prix minimal ou maximal négatif, un prix minimal supérieur au prix maximal,
               une seule date renseignée, une date de fin antérieure à la date de début ou un
               critère de tri inconnu
         When  l'utilisateur lance la recherche
         Then  la recherche est refusée et l'utilisateur voit une indication du critère invalide

AC-01.5  Given une catégorie inexistante
         When  l'utilisateur tente de filtrer le catalogue avec cette catégorie
         Then  le filtre est refusé et l'utilisateur est informé que la catégorie n'existe pas

AC-01.6  Given aucun objet correspondant aux critères valides
         When  l'utilisateur lance la recherche
         Then  aucun objet ne correspond; l'interface indique clairement qu'aucun résultat
               n'a été trouvé
```

### US-02 — Gérer les catégories

En tant qu'**administrateur**, je veux créer, modifier et supprimer les catégories afin de
maintenir une classification utile du catalogue.

```text
AC-02.1  Given un administrateur et une catégorie valide
         When  il crée, renomme ou supprime cette catégorie
         Then  la liste des catégories reflète le changement et les utilisateurs peuvent
               sélectionner les catégories disponibles

AC-02.2  Given un visiteur non connecté ou un membre sans rôle administrateur
         When  il tente de créer, modifier ou supprimer une catégorie
         Then  l'action est refusée et aucune catégorie n'est modifiée

AC-02.3  Given une catégorie dont le nom existe déjà après suppression des espaces superflus
               et comparaison sans tenir compte des majuscules
         When  un administrateur tente de créer cette catégorie ou de renommer une catégorie
               avec ce nom
         Then  le doublon est refusé et la liste reste inchangée

AC-02.4  Given un nom vide ou une catégorie inexistante
         When  un administrateur tente de créer ou modifier une catégorie, ou de supprimer
               une catégorie absente
         Then  l'action est refusée et les catégories existantes restent inchangées
```

### US-03 — Classer et enrichir une annonce

En tant que **prêteur**, je veux associer une catégorie unique et des tags libres à mon annonce
afin qu'elle soit mieux classée et retrouvée par la recherche.

```text
AC-03.1  Given un prêteur propriétaire d'une annonce
         When  il choisit une catégorie existante ou aucune catégorie, et renseigne jusqu'à
               10 tags séparés par des virgules
         Then  la catégorie et les tags normalisés sont enregistrés et les tags sont visibles
               sur la fiche de l'objet

AC-03.2  Given des tags qui ne diffèrent que par la casse ou les espaces superflus
         When  le prêteur enregistre son annonce
         Then  chaque tag apparaît une seule fois, en minuscules et sans espaces superflus

AC-03.3  Given un membre qui n'est pas propriétaire de l'annonce
         When  il tente d'en modifier la catégorie ou les tags
         Then  la modification est refusée et l'annonce reste inchangée

AC-03.4  Given une catégorie inexistante, cette règle s'applique uniquement à la création/renommage de catégorie par l'admin
         When  le prêteur tente d'enregistrer l'annonce
         Then  l'enregistrement est refusé et l'utilisateur est informé de la donnée invalide
```

## 5. Hors périmètre

Ce que cette version ne fait **pas**, volontairement.

- Géolocalisation, carte ou filtre par ville, adresse ou distance.
- Recherche sémantique, tolérance avancée aux fautes de frappe ou moteur de recherche dédié.
- Autocomplétion et suggestion automatique de tags ou de mots-clés.
- Hiérarchie de catégories ou plusieurs catégories pour un même objet : une annonce a au plus
  une catégorie.
- Disponibilité à l'heure ou à la demi-journée : la recherche de disponibilité se fait par dates.
- Sauvegarde de recherches et alertes sur les nouveaux objets correspondant aux critères.
- Filtre séparé par tag : dans le MVP, les tags enrichissent la recherche par mot-clé.

## 6. Évaluation technique

### 6.1. Impacts par couche

| Couche | Impact |
|---|---|
| Base de données (tables, contraintes, migration) | Ajouter la persistance des catégories et des tags, puis leur association aux objets; garantir l'unicité des catégories sans distinction de casse/espaces et l'unicité des tags normalisés par objet. Une migration Alembic réversible est nécessaire. |
| Modèle métier (règles, où elles sont vérifiées) | Étendre la recherche existante avec la catégorie, les bornes de prix, le mot-clé sur le titre, la description et les tags, le tri autorisé et la disponibilité sur dates. La disponibilité doit exclure les objets ayant une réservation `active` qui chevauche la période, avec une sous-requête `NOT EXISTS`. Valider les périodes, prix, tags et transitions de catégories dans les schémas/services concernés. |
| API (routes, codes de statut) | Étendre la recherche des objets et permettre la lecture des catégories; ajouter les opérations de gestion des catégories et accepter la catégorie et les tags à la création/modification d'une annonce. Prévoir des refus pour les données invalides, les doublons, les ressources absentes et les actions interdites. |
| Autorisation (qui a le droit de quoi) | La recherche et la consultation des catégories sont publiques. Seul un administrateur peut gérer les catégories; seul le propriétaire peut modifier la catégorie et les tags de son annonce. L'identité et le rôle doivent provenir de l'utilisateur authentifié, pas des données fournies par le client. |
| Frontend (écrans, formulaires) | Ajouter au catalogue les filtres combinables, les options de tri et un état sans résultat; permettre de choisir une catégorie et saisir les tags dans les formulaires d'annonce; afficher les tags sur la fiche objet. Ajouter une interface d'administration pour les catégories. |
| Prérequis absents de l'existant | Les objets ne possèdent actuellement ni catégorie ni tags; les catégories ne sont pas modélisées. Le modèle utilisateur et le jeton ne portent pas de rôle administrateur, et aucun contrôle de rôle n'existe. La recherche existante ne couvre que le titre et un indicateur général de disponibilité; elle ne filtre pas selon une période. Les routes frontend chargent les pages de catalogue et de formulaire, mais les nouveaux contrôles et pages d'administration restent à créer. |

### 6.2. Risques

- **Sécurité :** sans rôle administrateur fiable, les opérations de gestion des catégories ne
  peuvent pas être protégées correctement. Le contrôle doit être fait côté serveur; masquer des
  actions dans l'interface ne suffit pas.
- **Données existantes :** les annonces actuelles n'ont pas de catégorie ni de tags. Elles doivent
  rester consultables après migration, sans catégorie et sans tags si aucune valeur n'est fournie.
  La suppression d'une catégorie déjà attribuée doit éviter les références orphelines.
- **Performance :** la recherche sur titre, description et tags ainsi que le filtre de
  disponibilité doivent rester efficaces avec la pagination du catalogue; les mesures et
  l'indexation pourront être réévaluées lorsque le volume d'annonces augmentera.

### 6.3. Taille estimée

**L** — la feature touche le schéma de données, la recherche multi-critères, l'autorisation
administrateur encore absente, les annonces et plusieurs écrans frontend.

## 7. Options et compromis

Une ligne par choix structurant. La colonne « Décision » est remplie par vous, pas par l'agent.

| Question | Option A | Option B | Décision et raison |
|---|---|---|---|
| Initialisation des catégories | Précharger les quatre catégories proposées (`Bricolage`, `Audiovisuel`, `Camping`, `Électronique`) tout en permettant leur gestion par un admin | Créer les catégories uniquement depuis l'interface d'administration | option A, car le catalogue est immédiatement testable des le premier lancement de l'application, tout en laissant l'admin libre de les renommer, supprimer ou d'en ajouter|
| Suppression d'une catégorie utilisée | Refuser sa suppression tant que des annonces y sont rattachées | Supprimer la catégorie et détacher les annonces concernées | option B, Aucune annonce n'est perdue ni supprimée par erreur ; elles redeviennent simplement « sans catégorie » et restent visibles dans la recherche. (Plus simple et tolérant que de bloquer l'admin.)|
| Stockage des tags | Stocker les tags séparément et les associer aux annonces | Les stocker ensemble dans un champ de l'annonce | option A, Garantit l'unicité en base (normalisation minuscules), évite la duplication de texte et simplifie les requêtes de recherche SQL via jointure ou EXISTS.|
| Nombre maximal de tags par annonce | Limiter à 10 tags, selon la proposition du MVP | Choisir une autre limite ou ne pas imposer de limite | option A, Empêche le spam de mots-clés et garde un affichage propre sur la fiche objet.|
| Disponibilité sur une plage | Considérer les dates comme des journées et exclure tout chevauchement avec une réservation active | Définir une autre règle de bornes pour les dates de début et de fin |option A, Reprend la même logique que la création de réservation dans GearShare (date_debut <= autre_date_fin AND date_fin >= autre_date_debut) via un NOT EXISTS performant. |

## 8. MVP et itérations suivantes

- **MVP** : US-01, US-02 et US-03 : recherche combinable par mot-clé, catégorie, prix et
  disponibilité réelle sur deux dates; tri par prix croissant, prix décroissant ou date de
  publication récente; gestion administrateur des catégories; association d'une catégorie unique
  et de tags saisis par le prêteur. La recherche par mot-clé couvre le titre, la description et
  les tags.
- **V2** : amélioration de la pertinence et de la tolérance aux fautes après observation des
  recherches et des résultats sans correspondance.
- **Plus tard / backlog** : filtre dédié par tag, hiérarchie de catégories, géolocalisation,
  recherches sauvegardées et alertes.

## 9. Questions ouvertes

- Aucune question ouverte restante : les 5 choix structurants on été tranchés dans la section "Options et compromis".
