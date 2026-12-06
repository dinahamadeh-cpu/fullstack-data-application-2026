# Étape 5 : Index et `EXPLAIN ANALYZE`
### Générer du volume : 
 ```sql
    INSERT INTO items (owner_id, titre, tarif_jour)
        SELECT
            1,
            'Item de test ' || n,
            ROUND((1 + random() * 50)::numeric, 2)
        FROM generate_series(1, 200000) AS n;

 ```
### Mesures avec `EXPLAIN ANALYZE`

| Mesure | Sans index | Avec index |
|---|---:|---:|
| Execution Time (ms) | 22.033 ms | 0.029 ms |
| Type de noeud | Seq Scan |Index Scan using idx_items_titre | 

**Facteur d'accélération** 
Temps sans index / Temps avec index = 22.933/0.029 = 760.793 

Explication : l'index B-tree permet de retrouver les lignes correspondantes au titre recherché sans avoir à parcourir toute la table. 

### Cas subtils
#### (a) recherche de titre finissant par 123456

 ```sql
    EXPLAIN ANALYZE
    SELECT *
    FROM items
    WHERE titre LIKE '%123456';
```
 Résultat:

```
    Seq Scan on items  (cost=0.00..4370.05 rows=20 width=78) (actual time=46.951..58.343 rows=1 loops=1)
    Filter: ((titre)::text ~~ '%123456'::text)
    Rows Removed by Filter: 200003
    Planning Time: 0.617 ms
    Execution Time: 58.372 ms
```
Index-B-tree sur titre n'accélère pas une recherche joker au debut (%)

#### (b) filtre sur disponible

```sql
    CREATE INDEX idx_items_disponible
    ON items(disponible);

    -- recherche des items disponibles
    ANALYZE items;
    EXPLAIN ANALYZE
    SELECT *
    FROM items
    WHERE disponible = TRUE;
```
Résultat : 
```
 Seq Scan on items  (cost=0.00..3870.04 rows=200004 width=67) (actual time=0.017..37.677 rows=200004 loops=1)
   Filter: disponible
 Planning Time: 0.453 ms
 Execution Time: 47.075 ms
```

```sql
    -- on va mettre les dispoible = FALSE
    EXPLAIN ANALYSE 
    SELECT *
    FROM items
    WHERE disponible = FALSE;
```

résultat : 
```
 Index Scan using idx_items_disponible on items  (cost=0.29..4.31 rows=1 width=78) (actual time=0.037..0.038 rows=0 loops=1)
   Index Cond: (disponible = false)
 Planning Time: 0.055 ms
 Execution Time: 0.047 ms
`̀``