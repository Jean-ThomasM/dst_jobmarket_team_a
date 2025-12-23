# Prérequis Déploiement postgrest airfflow

```bash
cd <...>/deploy-infra-jobforgeek/deploy

sudo ./0-init_system_requirements.sh

kubectl apply -f 1-secrets_namespace-manifest.yml
```


# Déploiement

Cette db est déployée en même temps que airflow-jobforgeek, il n'y a donc pas de manifest dédié postgres-airflow

- Déploiement 
```bash
cd <...>/deploy-infra-jobforgeek/deploy

kubectl apply -f 12-airflow-manifest.yml
```

- Vérification déploiement
```bash
kubectl get all,secrets,pv,pvc,namespace -n namespace-jobforgeek
```

- Inspecter les logs
```bash
kubectl logs pod/statefulset-postgres-airflow-0 -n namespace-jobforgeek
```

- connexion Pod PostgreSQL en passant par le bash du conteneur
```bash
kubectl exec -it statefulset-postgres-airflow-0 -n namespace-jobforgeek -- bash

# dans le contener root@statefulset-postgres-0:/#
psql -U airflowuser -d db_airflow
```

- afficher les infos de connexions
```
\conninfo
```

- afficher les tables 
```bash
db_airflow=> \dt
```


# Mise à jour de l'image docker

## prérequis

- postgres déployé sur kubernetes via manifest


## modifications

- Modifier et tester postgres avant de rebuild l'image
```bash
cd /home/<user>/deploy-infra-jobforgeek/dev/postgres-airflow-jobforgeek
```

- Editer les fichiers `Dockerfile` et `init_user_db.sh`
- Ajout de fichiers (penser à les rajouter dans le Dockerfile avec un COPY)

## tests

- Déployer l’image pour la tester sur simple contener
```bash
docker run -d --name test-postgres \
-e POSTGRES_PASSWORD=mot_de_passe_superuser \
-e JOBUSER_PASSWORD=mot_de_passe_jobuser\
-p 5432:5432 <votre_user>/postgres-airflow-jobforgeek:<version>
```

- se connecter pour tester avec le superuser ou l'utilisateur jobuser
```bash
docker ps -a;
docker exec -it <contener_id> bash;

# dans le contener root@<contener_id>:/# 
psql -U postgres -d postgres
# ou
psql -U jobuser -d db_jobforgeek
```
- afficher les infos de connexions
```
\conninfo
```

## Rebuild

- Rebuilt l’image si modification (va l'enregistrer en local)
```bash
docker build  -t <votre_user>/postgres-airflow-jobforgeek:<version> .
```

- vérification image locale
```bash
docker images
```

- Si ok, push l’image sur votre repo docker hub
```bash
docker login

docker push <votre_user>/postgres-airflow-jobforgeek:<version> ;
```

- Redeployer le deployment fastapi en adaptant la version de l'image dans le manifest:
```yml
    spec:
      containers:
      - name: postgres
        image: tux212/postgres-airflow-jobforgeek:<version>
        env:
```