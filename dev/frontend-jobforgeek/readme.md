# Prérequis Déploiement FRONTEND

```bash
cd <...>/deploy-infra-jobforgeek/deploy

sudo ./0-init_system_requirements.sh

kubectl apply -f 1-secrets_namespace-manifest.yml
```

# Déploiement


- déploiement frontend
```bash
cd <...>/deploy-infra-jobforgeek/deploy

kubectl apply -f 04-frontend-manifest.yml
```

- déploiement ingress
```bash
kubectl apply -f 05-ingress-manifest.yml
```

Ce manifest déploie un Ingress qui redirige les flux HTTP/HTTPS vers un domaine appelé `jobforgeek.local`
```bash
navigateur → Traefik → frontend / api → postgres
```

> __L’Ingress Controller (Traefik)__ est une ressource Kubernetes qui décrit les règles de routage HTTP/HTTPS.
> - Il lit ces règles et agit comme un reverse proxy / load balancer.
> - Il expose un seul point d’entrée : l'adresse IP du serveur hote vers les différents services du cluster kubernetes
>
> Concrètement, Traefik écoute sur le port 80/443 du cluster et regarde la règle définie dans l'Ingress pour rediriger :
> - http://jobforgeek.local/ → vers le service-frontend, donc affiche le site web<br>
> - http://jobforgeek.local/api/<endpoint> → vers le service-fastapi, execute l'api”
> 
> - __Toute requête dont le header ne contient pas jobforgeek.local sera rejetée. Même avec l'adresse ip de l'hote hébergeant le front__

<br>
Pour afficher le site web il faut d'abord indiquer où se trouve jobforgeek.local :

__Windows__:
  - lancer le bloc note en tant que Administrateur
  - Ouvrir le fichiers `c:\windows\system32\drivers\etc\hosts`
  
__Linux / Mac__:
  - Editer le fichiers `/etc/hosts` et ajouter

Dans les deux cas ajouter
```bash
<@ip machine hôte du cluster kubernetes> jobforgeek.local
```

- tester avec un curl
```bash
curl -i http://jobforgeek.local/
curl -i http://jobforgeek.local/api/health
curl -i http://jobforgeek.local/api/health_db
```

- se rendre sur le navigateur et taper
```bash
http://jobforgeek.local/
```

# Mise à jour de l'image docker

## prérequis

- frontend déployé sur kubernetes via manifest

## modifications

- Modifier et tester le front avant de rebuild l'image
```bash
cd /home/<user>/deploy-infra-jobforgeek/dev/frontend-jobforgeek
```

- Editer les fichiers `Dockerfile` et `web-app/*`
- Ajout de fichiers: penser à les rajouter dans le Dockerfile avec un COPY
- En cas d'ajout de module, penser à regénérer le requirement.txt
```bash
pip freeze > requirements.txt
```

## tests

- afficher le site web
```bash
http://jobforgeek.local/
```

## Rebuild


```bash
cd /home/<user>/deploy-infra-jobforgeek/dev/frontend-jobforgeek

docker build  -t <votre_user>/frontend-jobforgeek:<version> .
```

- vérification image locale
```bash
docker images
```

- Si ok, push l’image sur votre repo docker hub
```bash
docker login

docker push <votre_user>/frontend-jobforgeek:<version>
```

- Redeployer le deployment fastapi en adaptant la version de l'image dans le manifest:
```yml
    spec:
      containers:
      - name: frontend
        image: tux212/frontend-jobforgeek:<version>
        ports:
        - containerPort: 80
```