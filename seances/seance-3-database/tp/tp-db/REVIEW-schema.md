## Réponse étape 2 : 
Pour GearShare, je pense qu'il ne faut pas supprimer automatiquement l'historique des réservations lorsqu'un utilisateur supprime son compte.

En effet, les réservations représentent des échanges entre plusieurs utilisateurs. Supprimer cet historique pourrait faire perdre des informations importantes aux personnes qui ont emprunté ou prêté du matériel.

Je propose donc le comportement suivant :

Les items du propriétaire : ils ne doivent plus être disponibles à la location après la suppression de son compte.
Les emprunts effectués par l'utilisateur : ils doivent être conservés pour garder une trace des transactions passées.
L'historique des réservations : il doit être conservé, même si l'un des utilisateurs supprime son compte.

Une solution serait de désactiver le compte plutôt que de supprimer définitivement l'utilisateur. Cela permettrait de conserver l'intégrité de la base de données et l'historique des échanges.

Ce choix est préférable pour GearShare, car il protège les informations liées aux transactions entre utilisateurs.

## Review

| Point de contrôle | OK / KO | Ce que j'ai corrigé |
|---|---|---|
| Chaque table a une clé primaire | OK  | chaque table possède une clé primaire (`items`,`users`,`reservations`,`avis`,`tags`) sauf `items_tag` qui a une clé primaire composée  |
| Les clés étrangères sont déclarées avec `REFERENCES` |ok | toutes mes clés étrangères sont déclarées |
| Les `ON DELETE` sont explicites et cohérents avec le métier |ok | pas de cascade pour les users, avec cascade pour le matériel, les avis, tags et reservations |
| La règle « un seul avis par réservation » est garantie par une contrainte `UNIQUE` | ok | `CONSTRAINT avis_reservation_id_key UNIQUE (reservation_id)`|
| La note est bornée par un `CHECK (note BETWEEN 1 AND 5)` | ok | `avis_note_check CHECK (note BETWEEN 1 AND 5)`|
| La table de liaison item/tag a une clé primaire composite | ok |`item_tags_pkey PRIMARY KEY (item_id, tag_id)` |
| Le libellé de tag est `UNIQUE` |ok | `tags_libelle_key UNIQUE (libelle)`|
| Les contraintes sont nommées | ok | |
| Des index existent sur les clés étrangères |ok | index ajoutés sur les FK utilisées pour les jointures |
| Le non-chevauchement est réellement garanti (contrainte) ou explicitement laissé à l'applicatif | ok | |
| Aucun type flottant pour un montant, aucun `TIMESTAMP` sans fuseau |ok | utilisation de `TIMESTAMPZ`pour l'heure, `NUMERIC` pour prix et autre |
