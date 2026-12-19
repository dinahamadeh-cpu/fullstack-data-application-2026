# Provisionnement du premier admin

La création d'un compte par l'application attribue toujours le rôle `member`. Le rôle admin
n'est pas accepté depuis les données d'inscription et il n'existe pas d'écran pour promouvoir
des comptes.

Pour le MVP, un opérateur autorisé peut promouvoir un compte existant manuellement :

1. Créer le compte avec le parcours d'inscription normal.
2. Se connecter à la base avec le mécanisme d'accès sécurisé déjà utilisé pour l'environnement.
3. Vérifier l'identité du compte à partir de son adresse connue, relever son `id`, puis lancer
   dans une transaction une mise à jour paramétrée :

   ```sql
   UPDATE users
   SET role = 'admin'
   WHERE id = :user_id AND role = 'member';
   ```

4. Vérifier qu'exactement une ligne a été modifiée et que l'adresse du compte correspond à la
   personne attendue. Si aucune ligne ou plusieurs lignes sont concernées, annuler la transaction
   et investiguer avant toute nouvelle tentative.
5. Valider la transaction seulement après cette vérification.

Ne pas ajouter un rôle admin dans le formulaire d'inscription et ne pas inscrire d'identifiants,
de mots de passe ou de secrets dans ce document. Le rôle étant relu depuis la base à chaque
requête authentifiée, une nouvelle connexion n'est pas nécessaire pour que la promotion prenne
effet.
