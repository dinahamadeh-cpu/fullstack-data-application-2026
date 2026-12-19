# Fiche feature — Espace de modération et signalements

> Les sections 1 à 5 décrivent le **quoi** et le **pourquoi** ; les sections 6 à 8 le **coût** et
> les **décisions**. Rien sur le **comment** détaillé : c'est le rôle du plan d'implémentation.

**Statut** : validé
**Auteurs** :
**Date** : 2026-12-19

## 1. Le problème

Les utilisateurs ne disposent pas d'un moyen structuré pour alerter l'équipe lorsqu'une annonce
semble frauduleuse ou propose un objet interdit, ou lorsqu'un comportement abusif est lié à une
annonce. Sans espace centralisé, les signalements sont difficiles à examiner et à traiter de
manière cohérente.

Les motifs et les règles de traitement sont exprimés : un membre connecté fournit un motif et un
commentaire ; un administrateur examine le dossier et décide de le valider ou de le rejeter,
avec la possibilité de suspendre l'annonce.

## 2. L'hypothèse et la métrique

> *Si les utilisateurs peuvent signaler une annonce avec un motif clair et si les administrateurs
> disposent d'un espace dédié pour examiner ces dossiers, alors les annonces suspectes et les
> comportements abusifs liés à une annonce pourront être traités de façon plus cohérente.*

- **Métrique** : nombre de signalements reçus, délai médian entre leur création et leur traitement,
  et part des dossiers validés qui aboutissent à une suspension. Ces indicateurs décrivent
  l'activité de modération mais ne prouvent pas à eux seuls une baisse des abus.

## 3. Les utilisateurs concernés

- **Membre connecté** : signale une annonce, choisit un motif et décrit la situation dans un
  commentaire.
- **Administrateur** : consulte l'ensemble des dossiers, examine les informations du signalement
  et de l'annonce, puis valide ou rejette le dossier ; il peut également suspendre l'annonce.
- **Propriétaire de l'annonce** : est concerné par l'examen et une éventuelle suspension de son
  annonce, sans pouvoir signaler son propre objet.

## 4. User stories et critères d'acceptation

Format des stories : *En tant que [rôle], je veux [action] afin de [bénéfice].*
Format des critères : *Given / When / Then*, observables de l'extérieur. **Incluez les cas de
refus** (non connecté, pas le droit, ressource absente, doublon, donnée invalide).

### US-01 — Signaler une annonce

En tant que membre connecté, je veux signaler une annonce avec un motif et un commentaire afin
qu'un administrateur puisse examiner un contenu suspect ou un comportement abusif lié à cette
annonce.

```text
AC-01.1  Given une annonce existante qui n'appartient pas au membre
         When  celui-ci choisit un motif parmi arnaque, objet_interdit, comportement ou autre
               et saisit un commentaire
         Then  un dossier est créé avec le membre comme auteur, l'annonce, le motif, le commentaire
               et l'état en_attente

AC-01.2  Given un membre non connecté
         When  il tente de signaler une annonce
         Then  le signalement est refusé et aucun dossier n'est créé

AC-01.3  Given un membre qui possède l'annonce
         When  il tente de signaler son propre objet
         Then  le signalement est refusé et aucun dossier n'est créé

AC-01.4  Given un membre ayant déjà signalé cette annonce, quel que soit l'état de son dossier
         When  il tente de la signaler à nouveau
         Then  le nouveau signalement est refusé et le dossier existant reste inchangé

AC-01.5  Given une annonce inexistante, un motif non proposé ou un commentaire manquant
         When  un membre tente de soumettre un signalement
         Then  la demande est refusée et aucun dossier incomplet ou invalide n'est créé
```

### US-02 — Examiner et traiter les dossiers

En tant qu'administrateur, je veux consulter les signalements et décider pour chacun s'il est
valide ou rejeté afin de traiter les alertes dans un espace centralisé.

```text
AC-02.1  Given un administrateur connecté
         When  il consulte l'espace de modération
         Then  il retrouve les dossiers avec leur état et peut examiner le motif, le commentaire,
               l'annonce et l'auteur du signalement

AC-02.2  Given un dossier en_attente
         When  l'administrateur le valide
         Then  son état devient valide

AC-02.3  Given un dossier en_attente
         When  l'administrateur le rejette
         Then  son état devient rejete

AC-02.4  Given un membre qui n'a pas le rôle administrateur
         When  il tente de consulter l'ensemble des signalements ou de traiter un dossier
         Then  l'accès est refusé et aucune information globale de modération n'est révélée

AC-02.5  Given un dossier déjà valide ou rejete
         When  un administrateur tente de le traiter à nouveau
         Then  la demande est refusée et son état reste inchangé

AC-02.6  Given un identifiant de dossier inexistant
         When  un administrateur tente de l'examiner ou de le traiter
         Then  aucun dossier n'est présenté comme disponible et aucun état n'est modifié
```

### US-03 — Suspendre une annonce signalée

En tant qu'administrateur, je veux pouvoir suspendre l'annonce d'un dossier validé afin d'empêcher
qu'une annonce jugée problématique continue à être proposée.

```text
AC-03.1  Given un dossier en_attente associé à une annonce
         When  l'administrateur rejette le dossier
         Then  l'annonce n'est pas suspendue par cette décision

AC-03.2  Given un dossier en_attente associé à une annonce
         When  l'administrateur valide le dossier et choisit de suspendre l'annonce
         Then  l'annonce est suspendue et n'est plus proposée au public comme annonce disponible

AC-03.3  Given un membre qui n'a pas le rôle administrateur
         When  il tente de suspendre une annonce au titre de la modération
         Then  l'action est refusée et l'annonce conserve son état
```

## 5. Hors périmètre

Cette version ne fait volontairement pas :

- Permettre un signalement autonome d'un utilisateur sans annonce associée.
- Suspendre ou bannir un compte utilisateur ; seule la suspension d'une annonce est prévue.
- Accepter des signalements anonymes ; l'auteur doit être connecté.
- Envoyer des notifications par e-mail, push ou temps réel lors de la création ou du traitement
  d'un dossier.
- Proposer une procédure d'appel ou de contestation d'une décision.
- Permettre à l'auteur de modifier ou supprimer son signalement après envoi, ou de rouvrir un
  dossier traité.

## 6. Évaluation technique

### 6.1. Impacts par couche

| Couche | Impact |
|---|---|
| Base de données (tables, contraintes, migration) | Ajouter la persistance des signalements liés à une annonce et à leur auteur, avec motif, commentaire, état et dates utiles. Garantir l'unicité du couple auteur-annonce et la validité des valeurs de motif et d'état par des contraintes adaptées. Prévoir une migration réversible. |
| Modèle métier (règles, où elles sont vérifiées) | À la création, dériver l'auteur du compte authentifié, vérifier l'existence de l'annonce et refuser l'auto-signalement. Un dossier est créé en attente, ne peut être traité qu'une fois et n'est ni modifiable ni supprimable par son auteur. La validation ou le rejet relève d'un administrateur ; la suspension de l'annonce est une action distincte et facultative. |
| API (routes, codes de statut) | Ajouter les opérations de création, consultation globale et traitement des signalements, ainsi que l'action de suspension. Appliquer les validations de motif et de commentaire. Différencier l'absence d'authentification, l'absence de droits, l'auto-signalement (403 ou 422 selon la convention retenue), le doublon, les données invalides et les ressources absentes. |
| Autorisation (qui a le droit de quoi) | Un membre connecté peut créer un signalement uniquement pour une annonce appartenant à un autre utilisateur. La consultation globale, le traitement et la suspension sont réservés au rôle `admin` ; un `member` reçoit un refus d'accès. Les identifiants de l'auteur et les droits ne sont jamais déterminés à partir de valeurs déclarées par le client. |
| Frontend (écrans, formulaires) | Ajouter un formulaire de signalement accessible depuis une annonce et un espace `/admin/signalements` réservé aux administrateurs, présentant les dossiers et leurs actions de traitement. Afficher les erreurs de saisie, de doublon et d'autorisation sans exposer de dossiers à un membre. |
| Prérequis absents de l'existant | L'authentification, les rôles `member`/`admin`, un contrôle `AdminUser` côté API et une page d'administration des catégories constituent des précédents réutilisables. En revanche, aucun modèle, schéma, dépôt, service, route ou écran de signalement n'existe. L'annonce possède un champ `disponible` lié au prêt, mais pas de statut distinct de suspension ou de masquage de l'annonce ; il ne faut pas confondre indisponibilité et suspension de modération. Aucun contrôle administrateur de suspension d'annonce n'est présent. |

### 6.2. Risques

- **Sécurité** : la liste globale et toute action de traitement doivent être protégées côté serveur,
  pas seulement masquées dans l'interface. Les commentaires sont des contenus non fiables à
  afficher comme texte. L'auteur et la propriété de l'annonce doivent être vérifiés à partir de
  données fiables.
- **Données existantes** : les annonces peuvent être supprimées en cascade avec leurs données
  liées. La règle de conservation ou de suppression des signalements associés doit être définie
  avant la migration. La suspension de modération doit rester distincte de l'indisponibilité
  choisie par le propriétaire.
- **Performance** : l'espace d'administration doit rester utilisable lorsque le nombre de
  signalements augmente ; prévoir un ordre stable et, si nécessaire, une pagination de la liste.

### 6.3. Taille estimée

**M** — la feature ajoute une nouvelle donnée métier avec des règles d'unicité et d'état, un
parcours de création sécurisé, des opérations réservées aux administrateurs et deux interfaces
utilisateur. La modération reste circonscrite aux annonces, sans notification ni appel.

## 7. Options et compromis

Une ligne par choix structurant. La colonne « Décision » est remplie par vous, pas par l'agent.

| Question | Option A | Option B | Décision et raison |
|---|---|---|---|
| Quelle longueur maximale pour le commentaire ? | Limiter à 500 caractères ; facilite une lecture rapide, mais peut empêcher de décrire un contexte complexe. | Limiter à 2 000 caractères ; permet davantage de contexte, mais allonge les dossiers à examiner. | option a, Suffisant pour expliquer clairement un motif de signalement tout en gardant les dossiers rapides à lire dans /admin/signalements et cohérent avec le MVP.|
| Quel effet précis donner à une suspension ? | Masquer l'annonce au public et empêcher les nouvelles réservations, sans modifier les réservations existantes ; effet ciblé, mais les prêts déjà engagés restent à gérer séparément. | Masquer l'annonce et annuler également les réservations qui n'ont pas commencé ; protège davantage les utilisateurs, mais peut perturber des engagements existants. |option a, effet ciblé, simple et sans risque de casser des prêts déjà en cours. (Utiliser un champ dédié sur Item, ex. suspendue: bool = False, distinct de disponible.) |
| Une suspension peut-elle être levée ? | Autoriser un administrateur à rétablir l'annonce après examen ; permet de corriger une erreur ou une situation résolue, mais exige une action et une règle de suivi supplémentaires. | Rendre la suspension définitive dans le MVP ; simplifie le cycle de vie, mais ne permet pas de rétablir une annonce suspendue à tort. | option b, Simplifie le cycle de vie (pas de route ni d'historique de rétablissement à coder pour le MVP). Le rétablissement pourra être ajouté en V2. |

## 8. MVP et itérations suivantes

- **MVP** : US-01 création d'un signalement par un membre connecté ; US-02 consultation et
  traitement des dossiers par un administrateur ; US-03 suspension facultative d'une annonce après
  validation. Les dossiers suivent uniquement le cycle `en_attente` vers `valide` ou `rejete`.
- **V2** : à définir selon les décisions retenues, notamment les règles de rétablissement d'une
  annonce et la gestion des réservations existantes lors d'une suspension.
- **Plus tard / backlog** : notifications, procédure d'appel, signalement autonome d'un utilisateur
  ou actions de suspension de compte, chacune à cadrer dans une fiche distincte.

## 9. Questions ouvertes

- Aucune question ouverte restante : les 3 choix structurants ont été tranchés dans la section « Options et compromis » (commentaire limité à 500 caractères, suspension masquant l'annonce et bloquant les nouvelles réservations sans annuler l'existant, et suspension définitive dans le MVP).
- La règle de suppression des signalements lors de la suppression d'une annonce (`ON DELETE CASCADE`) et le code de statut de l'auto-signalement (`403` ou `422`) seront précisés dans le plan d'implémentation.
