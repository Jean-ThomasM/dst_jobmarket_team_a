- se connecter à la base 
```bash
kubectl exec -it statefulset-postgres-0 -n namespace-jobforgeek -- bash
```

- dans le contener `root@statefulset-postgres-0:/#`
```bash
psql -U jobuser -d db_jobforgeek
```

- lancer la copie
```sql
\copy (
    SELECT 
        offre_id,
        run_id,
        rome,
        romecode,
        romelibelle,
        appellationlibelle,
        dept_std,
        insee_commune,
        ville_std,
        codepostal,
        latitude,
        longitude,
        intitule,
        REPLACE(description, E'\n', ' ') AS description,
        entreprise_nom,
        typecontrat,
        naturecontrat,
        alternance,
        accessibleth,
        offresmanquecandidats,
        salaire_libelle,
        salaire_min_an,
        salaire_max_an,
        salaire_mid_an,
        quality_score_global,
        annee,
        mois_yyyymm,
        trimestre,
        REPLACE(competences_txt, E'\n', ' ') AS competences_txt,
        REPLACE(langues_txt, E'\n', ' ') AS langues_txt,
        REPLACE(formations_txt, E'\n', ' ') AS formations_txt,
        REPLACE(qualites_txt, E'\n', ' ') AS qualites_txt,
        REPLACE(salaire_complements_txt, E'\n', ' ') AS salaire_complements_txt,
        refreshed_at
    FROM gold.offres
    LIMIT 1
) TO '/tmp/offres_clean.csv' CSV HEADER ENCODING 'UTF8' QUOTE '"' ESCAPE '"';
```

ensuite sur votre machine executer
```bash
kubectl cp namespace-jobforgeek/statefulset-postgres-0:/tmp/offres_clean.csv ./offres_clean.csv
```

et ensuite traiter les , comme des separateurs de colonne dans excel

