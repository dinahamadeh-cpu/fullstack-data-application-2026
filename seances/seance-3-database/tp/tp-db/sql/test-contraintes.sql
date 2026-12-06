-- TEST 1 : Note supérieure à 5 -- Résultat attendu : CHECK
INSERT INTO avis (reservation_id, note, commentaire) VALUES (12, 6, 'Note hors limites');
-- ERROR:  new row for relation "avis" violates check constraint "avis_note_check"


-- TEST 2 : Deux avis pour une réservation -- Résultat attendu : UNIQUE
INSERT INTO avis (reservation_id, note, commentaire) VALUES (12, 5, 'Premier avis valide');
INSERT INTO avis (reservation_id, note, commentaire) VALUES (12, 4, 'Deuxième avis interdit');
--ERROR:  duplicate key value violates unique constraint "avis_reservation_id_key"

-- TEST 3 : Deux tags avec le même libellé -- Résultat attendu : UNIQUE
INSERT INTO tags (libelle) VALUES ('test_gearshare_2');
INSERT INTO tags (libelle) VALUES ('test_gearshare_2');
--ERROR:  duplicate key value violates unique constraint "tags_libelle_key"

-- TEST 4 : Avis sur une réservation inexistante -- Résultat attendu : FOREIGN KEY
INSERT INTO avis (reservation_id, note, commentaire) VALUES (99999, 5, 'Réservation inexistante');
--ERROR:  insert or update on table "avis" violates foreign key constraint "avis_reservation_id_fkey"