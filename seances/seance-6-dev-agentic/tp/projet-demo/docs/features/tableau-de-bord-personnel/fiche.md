# Fiche feature — Tableau de bord personnel & historique financier

**Statut :** validé  
**Auteurs :**  
**Date :** 2026-12-19

## 1. Le problème
- Aujourd'hui, un utilisateur connecté n'a aucune vue d'ensemble de son activité sur GearShare : il doit consulter ses annonces et ses réservations une par une pour savoir quels objets sont loués, où en sont ses emprunts, et combien il a gagné ou dépensé.
- Le besoin concerne aussi bien les prêteurs que les emprunteurs, y compris les utilisateurs qui cumulent ces rôles et les nouveaux utilisateurs sans activité. Le suivi de son activité et l'export de son historique doivent rester strictement personnels.

## 2. L'hypothèse et la métrique
> *Si nous regroupons les prêts, les emprunts, le bilan financier et l'export de l'historique dans un espace personnel, alors les utilisateurs pourront suivre leur activité et leurs dépenses ou revenus sans consulter leurs annonces et réservations une par une.*

- **Métrique :** part des utilisateurs connectés qui consultent leur espace personnel, ainsi que part de ceux qui téléchargent leur historique CSV ; suivre également le taux d'utilisation des vues prêts, emprunts et bilan.

## 3. Les utilisateurs concernés
- **Prêteur :** suit ses objets proposés, leur taux d'occupation et les revenus associés aux réservations terminées.
- **Emprunteur :** retrouve ses emprunts actifs, passés ou annulés et ses dépenses associées aux réservations terminées.
- **Utilisateur ayant les deux rôles :** consulte les vues prêteur et emprunteur dans le même espace.
- **Nouvel utilisateur sans activité :** voit un état vide clair et des totaux à zéro, sans erreur.
- **Administrateur :** ne consulte dans cet espace que ses propres données, comme tout autre utilisateur connecté.

## 4. User stories et critères d'acceptation

### US-01 — Consulter mon espace personnel

En tant qu'**utilisateur connecté**, je veux retrouver mes prêts, mes emprunts et mon bilan dans un espace unique afin de comprendre rapidement mon activité sur GearShare.

```text
AC-01.1  Given un utilisateur connecté ayant une activité de prêteur et d'emprunteur
         When il consulte son espace personnel
         Then les vues « Mes objets prêtés », « Mes emprunts » et « Revenus / dépenses » sont accessibles.

AC-01.2  Given un visiteur non connecté
         When il tente d'accéder à son espace personnel
         Then l'accès lui est refusé et il est invité à se connecter.

AC-01.3  Given un utilisateur qui tente de demander les données d'un autre compte
         When il consulte son espace personnel ou son historique
         Then seules ses propres données sont affichées et aucune donnée de l'autre compte n'est révélée.

AC-01.4  Given un utilisateur connecté sans annonce ni réservation
         When il consulte son espace personnel
         Then les vues s'affichent dans un état vide clair, avec des totaux à zéro et sans erreur.
```

### US-02 — Suivre mes objets prêtés et leur occupation

En tant que **prêteur**, je veux voir mes objets et leur taux d'occupation afin de suivre l'utilisation de mes annonces.

```text
AC-02.1  Given un prêteur possédant plusieurs objets
         When il consulte « Mes objets prêtés »
         Then seuls ses objets sont affichés, avec le taux d'occupation associé à chacun.

AC-02.2  Given un objet dont toutes les réservations sur la période de référence sont annulées
         When son taux d'occupation est affiché
         Then ces réservations annulées ne contribuent pas aux jours occupés.

AC-02.3  Given un utilisateur sans objet prêté ou sans jour occupé sur la période de référence
         When il consulte la vue des objets prêtés
         Then la liste est vide ou le taux est affiché à 0 %, sans division par zéro ni erreur.

AC-02.4  Given une tentative d'inclure les objets d'un autre propriétaire
         When la vue est consultée
         Then aucun objet ni indicateur appartenant à cet autre propriétaire n'est affiché.
```

### US-03 — Retrouver mes emprunts

En tant qu'**emprunteur**, je veux retrouver mes réservations actives, passées et annulées afin de suivre mes locations et consulter mon historique.

```text
AC-03.1  Given un emprunteur ayant des réservations actives, terminées et annulées
         When il consulte « Mes emprunts »
         Then chaque réservation apparaît dans la catégorie correspondant à son état.

AC-03.2  Given un emprunteur n'ayant aucune réservation
         When il consulte « Mes emprunts »
         Then un état vide explicite est affiché et aucune erreur n'est présentée.

AC-03.3  Given un utilisateur tente d'afficher les emprunts d'un autre compte
         When il consulte cette vue
         Then seules ses propres réservations d'emprunteur sont visibles.
```

### US-04 — Consulter mon bilan financier

En tant qu'**utilisateur**, je veux voir les revenus de mes objets prêtés et les dépenses de mes emprunts terminés afin d'avoir un aperçu financier de mon activité.

```text
AC-04.1  Given un utilisateur ayant des réservations terminées comme prêteur et comme emprunteur
         When il consulte son bilan
         Then les revenus et les dépenses sont présentés séparément et calculés à partir des montants figés disponibles de ses réservations terminées.

AC-04.2  Given une réservation active, annulée ou en litige
         When le bilan financier est calculé
         Then son montant n'est inclus ni dans les revenus ni dans les dépenses des réservations terminées.

AC-04.3  Given un utilisateur sans réservation terminée avec montant disponible
         When il consulte son bilan
         Then les revenus et les dépenses affichent zéro.

AC-04.4  Given une réservation terminée dont le montant figé est absent
         When le bilan est consulté
         Then le montant manquant n'est pas remplacé par le tarif actuel de l'annonce et l'utilisateur est averti que le bilan est incomplet.

AC-04.5  Given un utilisateur tente d'inclure le bilan financier d'un autre compte
         When le bilan est calculé
         Then aucun revenu ni aucune dépense de cet autre compte n'est inclus.
```

### US-05 — Exporter mon historique de réservations

En tant qu'**utilisateur connecté**, je veux télécharger mon historique de réservations en CSV afin de le consulter ou de l'utiliser pour ma comptabilité personnelle.

```text
AC-05.1  Given un utilisateur ayant des réservations comme prêteur ou emprunteur
         When il télécharge son historique
         Then le fichier CSV contient ses réservations, leur état et les informations utiles à leur identification, sans réservation appartenant uniquement à un autre compte.

AC-05.2  Given un utilisateur sans réservation
         When il télécharge son historique
         Then un CSV valide contenant les en-têtes et aucune ligne de réservation est téléchargé.

AC-05.3  Given un champ texte de l'historique commençant par =, +, -, @, une tabulation ou un retour chariot
         When le CSV est généré
         Then sa valeur est neutralisée afin qu'elle ne soit pas interprétée comme une formule par un tableur.

AC-05.4  Given un visiteur non connecté ou un utilisateur tentant d'exporter l'historique d'un tiers
         When il demande un export
         Then l'accès est refusé ou l'export est limité exclusivement à l'historique du compte connecté.
```

## 5. Hors périmètre
- Modification ou annulation des réservations depuis le tableau de bord ; la page reste en lecture seule et peut proposer des liens vers les pages existantes.
- Gestion réelle des paiements, facturation, versements, intégration bancaire ou Stripe, calcul de TVA ou de commissions.
- Calcul de revenus ou dépenses réellement encaissés ; le bilan est un indicateur établi à partir des réservations terminées et de leurs montants figés disponibles.
- Export PDF ou Excel `.xlsx` ; seul le CSV est inclus.
- Graphiques avancés, prévisions, comparaisons entre utilisateurs ou vue administrateur multi-utilisateurs.
- Filtres de période complexes et envoi de l'export par e-mail.

## 6. Évaluation technique

### 6.1. Impacts par couche

| Couche | Impact |
|---|---|
| Base de données (tables, contraintes, migration) | Aucune nouvelle donnée persistante n'est nécessaire a priori ; les vues et agrégations sont calculées à la demande. Les montants figés de réservation existent déjà, mais sont nullable. |
| Modèle métier (règles, où elles sont vérifiées) | Définir les réservations terminées comme seules contributrices au bilan ; calculer séparément les montants dus au rôle de prêteur et d'emprunteur. Définir le dénominateur et la période du taux d'occupation. |
| API (routes, codes de statut) | Ajouter des lectures agrégées pour le tableau de bord et un téléchargement CSV. Prévoir des en-têtes de téléchargement adaptés (`text/csv; charset=utf-8` et `Content-Disposition` avec nom de fichier sûr) et neutraliser les cellules à risque de formule. |
| Autorisation (qui a le droit de quoi) | Requérir un utilisateur authentifié ; fonder toutes les sélections et agrégations sur son identité, y compris pour un administrateur. Ne pas accepter un identifiant de compte fourni par le client comme périmètre d'accès. |
| Frontend (écrans, formulaires) | Ajouter l'espace « Mon compte » avec les trois vues, les états vides, l'avertissement de bilan incomplet et une action de téléchargement CSV. Le frontend actuel sait rediriger vers la connexion après une erreur d'authentification. |
| Prérequis absents de l'existant | Aucun tableau de bord ou export CSV n'existe. Le modèle de réservation possède déjà un montant figé, mais il peut être absent sur des réservations historiques. La liste actuelle des réservations n'applique pas strictement le filtre de l'utilisateur connecté ; elle ne doit pas servir de base aux agrégations ou à l'export sans correction de ce contrôle. |

### 6.2. Risques
- **Sécurité :** fuite inter-utilisateurs possible si les requêtes d'agrégation ou d'export s'appuient sur la liste actuelle des réservations, qui n'impose pas le périmètre du compte connecté. L'injection CSV doit être neutralisée indépendamment de l'échappement syntaxique standard du CSV.
- **Données existantes :** les réservations terminées sans montant figé rendent le bilan incomplet. Les réservations ne représentent pas nécessairement des paiements effectivement encaissés.
- **Performance :** les compteurs et sommes doivent être effectués en base avec des filtres d'appartenance appliqués dans les requêtes ; éviter de charger tout l'historique en mémoire. Un export volumineux peut nécessiter une génération en flux.

### 6.3. Taille estimée
**M** — ajout d'une page et de lectures agrégées à travers le backend et le frontend, plus un export CSV sécurisé ; aucune migration n'est attendue, mais le cloisonnement des données et les cas historiques demandent des tests ciblés.

## 7. Options et compromis

Une ligne par choix structurant. La colonne « Décision » est remplie par vous, pas par l'agent.

| Question | Option A | Option B | Décision et raison |
|---|---|---|---|
| Période de référence du taux d'occupation | Fenêtre glissante fixe (par exemple les 30 derniers jours) | Période calendaire choisie ou autre période définie par le produit |option a, simple à calculé coté SQL, pas de sélecteur de date à développer dans le mvp et immédiatement parlant pour le prêteur |
| Calcul des jours occupés | Jours couverts par des réservations actives ou terminées | Jours couverts uniquement par des réservations terminées | option a,Reflète réellement l'occupation de l'objet (les réservations annulées sont exclues, comme exigé par AC-02.2). |
| Réservation terminée sans montant figé | Signaler le bilan comme incomplet et exclure le montant absent | Tenter une estimation à partir des données tarifaires disponibles |option a, Évite de fausser les revenus/dépenses avec un tarif actuel qui a pu changer depuis le prêt (cohérent avec AC-04.4). |
| Réservations en litige dans la vue des emprunts | Catégorie distincte « En litige » | Les regrouper avec les réservations actives jusqu'à résolution |option b, Garde les 3 catégories annoncées (actifs, passés, annulés) dans le MVP, avec un simple badge « En litige » si nécessaire.Garde les 3 catégories annoncées (actifs, passés, annulés) dans le MVP, avec un simple badge « En litige » si nécessaire.|
| Rôle d'une réservation dans l'export personnel | Inclure une seule ligne par réservation avec le rôle prêteur/emprunteur | Inclure une ligne distincte par rôle |option a,Évite les doublons dans le fichier CSV et rend le fichier directement exploitable dans Excel/Calc. (Un utilisateur ne peut normalement pas réserver son propre objet.)  |

## 8. MVP et itérations suivantes
- **MVP :** US-01 à US-05 ; tableau de bord en lecture seule, prêts et emprunts personnels, bilan des réservations terminées à partir des montants figés disponibles, et export CSV protégé contre l'injection.
- **V2 :** filtres de période simples et représentation plus détaillée de l'évolution des revenus et dépenses.
- **Plus tard / backlog :** graphiques avancés, prévisions, autres formats d'export et éventuelle intégration à la facturation ou aux paiements réels.

## 9. Questions ouvertes
- Aucune question ouverte restante : les 5 choix structurants ont été tranchés dans la section « Options et compromis » (fenêtre glissante de 30 jours, jours occupés sur réservations actives/terminées, bilan signalé incomplet si montant figé absent, litiges regroupés dans « Actifs » avec badge, et une seule ligne par réservation avec colonne `role` dans l'export CSV).
- Comme les réservations sont actuellement supprimées en cascade avec l'annonce, la question d'une réservation sans objet associé ne se pose pas dans le MVP.
