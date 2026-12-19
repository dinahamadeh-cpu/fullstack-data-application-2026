# Fiche feature — Messagerie interne liée aux réservations

> Copiez ce fichier dans `docs/features/<nom-feature>/fiche.md`. Les sections 1 à 5 décrivent le
> **quoi** et le **pourquoi** ; les sections 6 à 8 le **coût** et les **décisions**. Rien sur le
> **comment** détaillé : c'est le rôle du plan d'implémentation.

**Statut** : validé
**Auteurs** :
**Date** : 2026-12-19

## 1. Le problème

L'emprunteur et le propriétaire doivent pouvoir organiser la remise d'un objet et échanger des
informations pratiques ou techniques en lien avec leur réservation. Sans fil privé rattaché à
celle-ci, leurs échanges ne disposent pas d'un historique centralisé et consultable par les deux
parties.

Le besoin exprimé est de pouvoir poser une question, convenir d'un lieu de rendez-vous et retrouver
les messages associés à une réservation. L'existant ne propose pas encore de fil de discussion.

## 2. L'hypothèse et la métrique

> *Si chaque réservation dispose d'un fil privé entre l'emprunteur et le propriétaire, alors ils
> pourront mieux organiser la remise et résoudre leurs questions pratiques au même endroit que les
> informations du prêt.*

- **Métrique** : part des réservations donnant lieu à au moins un échange dans le fil. En
  complément, suivre le délai avant la première réponse et l'évolution des annulations ; ces
  indicateurs ne démontrent pas à eux seuls que la messagerie a causé une évolution.

## 3. Les utilisateurs concernés

- **Emprunteur** : échange avec le propriétaire au sujet de sa réservation, consulte l'historique
  et repère les nouveaux messages.
- **Propriétaire de l'objet** : répond à l'emprunteur et organise la remise ou les modalités du
  prêt.
- **Administrateur** : consulte et peut poster dans un fil conformément à son rôle, sans modifier
  l'état de lecture des participants.

## 4. User stories et critères d'acceptation

Format des stories : *En tant que [rôle], je veux [action] afin de [bénéfice].*
Format des critères : *Given / When / Then*, observables de l'extérieur. **Incluez les cas de
refus** (non connecté, pas le droit, ressource absente, doublon, donnée invalide).

### US-01 — Échanger dans le fil d'une réservation

En tant qu'emprunteur ou propriétaire, je veux envoyer et consulter des messages dans le fil de
notre réservation afin d'organiser le prêt et d'en conserver l'historique.

```text
AC-01.1  Given une réservation existante
         When  l'emprunteur ou le propriétaire ouvre son espace de discussion
         Then  il retrouve un fil unique associé à cette réservation et les messages déjà échangés

AC-01.2  Given un emprunteur, un propriétaire ou un administrateur autorisé
         When  il envoie un message contenant de 1 à 1 000 caractères
         Then  le message est conservé avec son auteur et apparaît dans l'historique du fil,
               du plus ancien au plus récent, dans un ordre stable

AC-01.3  Given un message vide ou contenant plus de 1 000 caractères
         When  un utilisateur autorisé tente de l'envoyer
         Then  l'envoi est refusé et aucun message n'est ajouté au fil

AC-01.4  Given un utilisateur connecté qui n'est ni l'emprunteur, ni le propriétaire, ni un
         administrateur
         When  il tente d'ouvrir le fil ou d'y envoyer un message
         Then  l'accès est refusé et aucun contenu ni message du fil ne lui est révélé

AC-01.5  Given un utilisateur non connecté
         When  il tente d'ouvrir un fil ou d'y envoyer un message
         Then  l'accès est refusé

AC-01.6  Given une réservation inexistante
         When  un utilisateur tente d'ouvrir ou d'utiliser son fil
         Then  le fil n'est pas présenté comme disponible et aucun message n'est créé
```

### US-02 — Repérer et consulter les messages non lus

En tant qu'emprunteur ou propriétaire, je veux repérer les messages reçus que je n'ai pas encore
consultés afin de ne pas manquer une réponse concernant la réservation.

```text
AC-02.1  Given des messages non lus envoyés par l'autre participant
         When  l'emprunteur ou le propriétaire ouvre le fil
         Then  ces messages sont marqués comme lus pour ce destinataire et son indicateur de
               messages non lus est mis à jour

AC-02.2  Given des messages envoyés par l'utilisateur lui-même
         When  cet utilisateur ouvre le fil
         Then  ses propres messages ne sont pas marqués comme non lus pour lui

AC-02.3  Given un administrateur qui consulte le fil
         When  les messages lui sont présentés
         Then  l'état de lecture de l'emprunteur et du propriétaire reste inchangé

AC-02.4  Given un utilisateur qui n'est pas autorisé à consulter le fil
         When  il tente de consulter l'indicateur ou l'historique des messages
         Then  aucune information sur les messages ou leur état de lecture ne lui est révélée
```

### US-03 — Consulter ou contribuer en tant qu'administrateur

En tant qu'administrateur, je veux pouvoir consulter et poster dans le fil d'une réservation afin
de remplir le rôle prévu par les règles de la plateforme sans agir à la place des participants.

```text
AC-03.1  Given un administrateur connecté et une réservation existante
         When  il ouvre le fil ou y poste un message valide
         Then  il peut consulter l'historique ou ajouter un message attribué à son propre compte

AC-03.2  Given un utilisateur qui n'a pas le rôle administrateur et qui n'est ni l'emprunteur ni
         le propriétaire de la réservation
         When  il tente d'utiliser le fil
         Then  sa demande est refusée et le fil reste inchangé

AC-03.3  Given un administrateur qui ouvre un fil contenant des messages non lus par les
         participants
         When  il consulte ces messages
         Then  les indicateurs de lecture des participants ne changent pas
```

## 5. Hors périmètre

Cette version ne fait volontairement pas :

- Ajouter des pièces jointes (images, fichiers, PDF ou audio).
- Envoyer des notifications en temps réel, par e-mail ou par push ; proposer un indicateur
  « en train d'écrire » ou des accusés de réception/lecture en direct.
- Modifier ou supprimer un message envoyé ; l'historique est immuable depuis l'interface produit.
- Créer des conversations de groupe : les échanges ordinaires restent limités à l'emprunteur et au
  propriétaire liés à la réservation.
- Permettre une messagerie ouverte entre utilisateurs sans lien avec une annonce ou une
  réservation, ni rechercher dans l'historique des messages.

## 6. Évaluation technique

### 6.1. Impacts par couche

| Couche | Impact |
|---|---|
| Base de données (tables, contraintes, migration) | Ajouter la persistance des messages liés à une réservation et à leur auteur, avec date de création, état de lecture et contrainte de longueur. Prévoir un ordre chronologique stable et des index adaptés aux consultations par réservation. Créer une nouvelle révision Alembic. |
| Modèle métier (règles, où elles sont vérifiées) | Déterminer les participants depuis la réservation et le propriétaire de son objet. Vérifier les droits à chaque lecture, envoi et mise à jour des états de lecture. Lors de l'ouverture par un participant, ne marquer comme lus que les messages reçus par ce participant ; la consultation par un administrateur ne change pas ces états. |
| API (routes, codes de statut) | Ajouter les opérations de consultation du fil, d'envoi de message et de mise à jour des messages reçus au chargement du fil. Valider le contenu entre 1 et 1 000 caractères. Traiter séparément l'absence d'authentification, la réservation absente, l'accès interdit et les données invalides. |
| Autorisation (qui a le droit de quoi) | Autoriser uniquement l'emprunteur de la réservation, le propriétaire de l'objet associé et un administrateur à lire ou poster. Un utilisateur connecté tiers doit être refusé. L'identité de l'auteur et celle du destinataire doivent être dérivées du compte authentifié et de la réservation, jamais déclarées librement par le client. |
| Frontend (écrans, formulaires) | Ajouter une entrée vers le fil depuis les informations de réservation, un affichage chronologique et un formulaire borné à 1 000 caractères. Afficher un indicateur de non-lus mis à jour au chargement/rafraîchissement, sans mécanisme temps réel. Prévoir l'accès administrateur sans modifier les états de lecture des participants. |
| Prérequis absents de l'existant | Aucun modèle, schéma, dépôt, service, route ou écran de messagerie n'est présent. L'authentification et le rôle `admin` existent, de même que les relations réservation-emprunteur et réservation-objet-propriétaire, mais les méthodes de consultation des réservations n'appliquent pas actuellement de contrôle d'accès fondé sur l'utilisateur fourni : les contrôles du fil devront être explicites. Le statut de réservation `refusée` n'existe pas dans le modèle actuel. |

### 6.2. Risques

- **Sécurité** : une erreur de contrôle d'accès peut divulguer des échanges privés. Les droits
  doivent être contrôlés sur chaque opération et sur la réservation réellement associée. Le
  contenu doit être affiché comme texte non fiable, sans interprétation de balisage fourni par
  l'utilisateur.
- **Données existantes** : les réservations sont actuellement supprimées en cascade avec leur
  annonce ou leur emprunteur. Il faut arbitrer si les messages suivent ces suppressions ou si
  l'exigence d'historique fiable impose une conservation/anonymisation. Une seule date `lu_at` par
  message suffit pour un message d'un participant destiné à l'autre, mais pas nécessairement pour
  suivre séparément la lecture d'un message d'administrateur par les deux participants.
- **Performance** : l'historique doit être ordonné et chargé efficacement lorsque le fil grossit.
  La pagination éventuelle et son ordre d'affichage devront préserver l'ordre chronologique.

### 6.3. Taille estimée

**M** — la feature ajoute une entité et une migration, des validations de contenu, des contrôles
d'accès spécifiques, une gestion des états de lecture ainsi que des interfaces backend et
frontend. Elle reste circonscrite à une conversation liée à chaque réservation, sans temps réel ni
pièces jointes.

## 7. Options et compromis

Une ligne par choix structurant. La colonne « Décision » est remplie par vous, pas par l'agent.

| Question | Option A | Option B | Décision et raison |
|---|---|---|---|
| Quand créer le fil ? | Le créer en même temps que la réservation ; garantit son existence immédiate, au prix d'enregistrements sans messages. | Le créer au premier accès ou envoi ; évite les fils vides, mais nécessite une création idempotente au premier usage. | option b, Évite les fils vides en base et simplifie le modèle de données : toute réservation existante expose immédiatement son fil (liste vide si aucun message).|
| Accès après annulation ou refus | Conserver l'historique en lecture seule ; préserve les échanges utiles au suivi d'un litige, mais exige une règle claire sur les statuts qui bloquent l'envoi. | Bloquer tout accès au fil ; limite la consultation après la fin du parcours, mais rend l'historique indisponible aux participants. |option A, Préserve la traçabilité des échanges en cas de litige après une annulation. (On ne traite que les statuts existants : seul annulee bloque l'envoi ; pas de statut refusee à inventer dans le MVP.) |
| Messages envoyés par un administrateur et suivi de lecture | Suivre séparément la lecture par chaque participant ; indicateur précis, avec une gestion de lecture plus détaillée. | Exclure les messages d'administrateur des indicateurs de non-lus des participants ; modèle plus simple, mais ces messages ne sont pas suivis dans leurs badges. |option b, Permet de garder un modèle simple avec un seul champ lu_at par message (NULL tant que non lu par l'autre participant) sans table de lecture dédiée par utilisateur. |
| Contenu composé uniquement d'espaces | Le refuser après suppression des espaces périphériques ; évite les messages visuellement vides. | L'accepter comme un contenu non vide selon sa longueur brute ; règle plus simple, mais moins intuitive. | option a, Un message vide visuellement (" ") n'a pas de valeur et doit être rejeté avec une erreur 422.|
| Conservation lors de la suppression d'une réservation ou d'un compte | Supprimer les messages avec la réservation et ses données liées ; cohérent avec les suppressions en cascade actuelles. | Conserver ou anonymiser les messages pour préserver l'historique ; meilleure traçabilité, avec des règles de rétention et de protection des données à définir. | option a, Cohérent avec le comportement actuel de GearShare pour les réservations et évite d'introduire des règles d'anonymisation hors MVP.|

## 8. MVP et itérations suivantes

- **MVP** : US-01 échange privé et historique chronologique avec validation de longueur et
  autorisation ; US-02 indicateur de messages non lus mis à jour à l'ouverture du fil ; US-03
  consultation et envoi autorisés pour les administrateurs, sans altération de la lecture des
  participants. Inclure un rechargement simple de la page pour voir les nouveaux messages.
- **V2** : notifications e-mail ou push, si leur valeur est confirmée.
- **Plus tard / backlog** : temps réel, présence ou indicateur de saisie, pièces jointes et
  recherche dans l'historique. Toute messagerie de groupe ou hors réservation reste hors périmètre
  tant qu'elle n'est pas cadrée dans une fiche distincte.

## 9. Questions ouvertes

- Aucune question ouverte restante : les 5 choix structurants ont été tranchés dans la section « Options et compromis ». Le statut « refusée » n'existant pas dans le modèle actuel, seule l'annulation (`annulee`) passe le fil en lecture seule.