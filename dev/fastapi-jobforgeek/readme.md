# Prérequis Déploiement FASTAPI

```bash
cd <...>/deploy-infra-jobforgeek/deploy

sudo ./0-init_system_requirements.sh

kubectl apply -f 1-secrets_namespace-manifest.yml
```

# Déploiement

- Déploiement fastapi
```bash
cd <...>/deploy-infra-jobforgeek/deploy

kubectl apply -f 03-fastapi-manifest.yml
```

- Vérification déploiement
```bash
kubectl get all,secrets,pv,pvc,namespace -n namespace-jobforgeek
```

- Inspecter les logs
```bash
kubectl logs pod/deployment-fastapi-<serial> -n namespace-jobforgeek
```

- pour tester l'api à partir de votre poste en local sans modifier les manifest, executer un port forward du service `service-fastapi`
```bash
kubectl port-forward service/service-fastapi 8000:80 -n namespace-jobforgeek
```

- dans le navigateur tester l'api
```bash
http://localhost:8000/docs
```

- tester en curl les endpoint
```bash
curl http://localhost:8000/health
curl http://localhost:8000/health_db
```


# Mise à jour de l'image docker

## prérequis

- postgres déployé sur kubernetes via manifest
- installer le package `libpq-dev` en local sur votre machine (prérequis au module python psycopg2)
```bash
sudo apt-get install libpq-dev
```
> ce package est installé dans l'image docker de fastapi

## modifications

- Modifier et tester l'api avant de rebuild l'image
```bash
cd /home/<user>/deploy-infra-jobforgeek/dev/fastapi-jobforgeek
```

- Editer les fichiers `Dockerfile` et `api/main.py`
- Ajout de fichiers: penser à les rajouter dans le Dockerfile avec un COPY
- En cas d'ajout de module, penser à regénérer le requirement.txt
```bash
pip freeze > requirements.txt
```

## tests

- exposer le pod postgres du cluster kubernetes vers l'extérieur
```bash
# Cela redirige le port 5432 de du Service Postgres vers le localhost.
# FastAPI local pourra se connecter à localhost:5432.
kubectl port-forward service/service-postgres 5432:5432 -n namespace-jobforgeek
```

- sourcer votre env de dev python
```bash
source <votre_env>/bin/activate
```

- exporter les variables que FastAPI attend :
```bash
export DB_HOST=localhost && \
export DB_PORT=5432 && \
export DB_NAME=db_jobforgeek && \
export DB_USER=jobuser && \
export DB_PASSWORD=JobuserPassword123;
```

- lancer l'api en local
```bash
cd deploy-infra-jobforgeek/dev/fastapi-jobforgeek/docker-images/api

uvicorn main:api --host 0.0.0.0 --port 8000 --reload
```

- tester les endpoint `/health` et `/health_db`
```bash
curl http://localhost:8000/health

curl http://localhost:8000/health_db
```

- dans le navigateur
```bash
http://localhost:8000/docs
```
<br>

![alt text](../../img/fastapi-health_healthdb.png)
<br>
<br>

![alt text](../../img/fastapi-health-result.png)
<br>

![alt text](../../img/fastapi-healthdb-result.png)

>  Les variables exportées seront affichées (pour le moment) dans les return de l'api.<br><br>Dans le cluster kubernetes, ces variables sont passées à l'api par le mafinest comportant les secrets


## Rebuild

- Rebuilt l’image si modification (va l'enregistrer en local)
```bash
cd /home/<user>/deploy-infra-jobforgeek/dev/fastapi-jobforgeek

docker build  -t <votre_user>/fastapi-jobforgeek:<version> .
```

- vérification image locale
```bash
docker images
```

- Déployer l’image pour la tester
```bash
# redirige le port 5432 de du Service Postgres vers le localhost.
# FastAPI local pourra se connecter à localhost:5432.
kubectl port-forward service/service-postgres 5432:5432 -n namespace-jobforgeek

# déploiement de l'images
docker run -d --name test-fastapi \
  --network="host" \
  -e DB_HOST=localhost \
  -e DB_PORT=5432 \
  -e DB_NAME=db_jobforgeek \
  -e DB_USER=jobuser \
  -e DB_PASSWORD=JobuserPassword123 \
  tux212/fastapi-jobforgeek:<version>
```
> Avec l'option --network="host", localhost dans le conteneur pointe vers la machine où le port-forward de postgres est actif."<br><br>Pas besoin de -p 8000:8000 car le conteneur partage l’interface réseau de la machine.

- Refaire les tests sur les urls et les endpoints


- Si ok, push l’image sur votre repo docker hub
```bash
docker login;
docker push <votre_user>/fastapi-jobforgeek:<version> ;
```

- Redeployer le deployment fastapi en adaptant la version de l'image dans le manifest:
```yml
    spec:
      containers:
      - name: fastapi
        image: tux212/fastapi-jobforgeek:<version>
        ports:
```


# RAJOUTER LIST DES ENDPOINTS !!