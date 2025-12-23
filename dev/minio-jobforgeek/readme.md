# Prérequis Déploiement  minio (datalake) 

```bash
cd <...>/deploy-infra-jobforgeek/deploy

sudo ./0-init_system_requirements.sh

kubectl apply -f 1-secrets_namespace-manifest.yml
```



# Déploiement

- Déploiement minio
```bash
cd <...>/deploy-infra-jobforgeek/deploy

kubectl apply -f 06-minio-manifest.yml
```

> [!TIP]
> il y a deux ports dans minio:  
> - 9000: pour l'api et interagir avec minio  
> - 9001: pour l'accès console ihm
> Ce statefulset va créer deux services:  
> - __service-minio__ de type cluster ip, utilisé pour atteindre l'api de minio afin d'interagir avec le datalake. Expose le port 9000 du contener sur le port 9000 dans le cluster.<br><br>
> __service-minio-console__ de type NodePort, utilisé pour atteindre la console depuis l'extérieur du cluster. Expose le port 9001 du contener sur le port 9001 dans le cluster qui lui même est exposé sur le port 30001 à l'extérieur du cluster.


- Vérification déploiement
```bash
kubectl get all,secrets,pv,pvc,namespace -n namespace-jobforgeek
```

- Inspecter les logs
```bash
kubectl logs pod/statefulset-minio-0 -n namespace-jobforgeek
```

- si ok executer le script de setup minio (création buckets, utilisateurs, policy etc..)
```bash
./07-setup-minio.sh
```

- analyser les logs du script d'initialisation
```bash
kubectl logs pod/statefulset-minio-0 -c minio-setup -n namespace-jobforgeek
```

- se rendre sur le navigateur et taper
```bash
http://<ip_host>:30001/
```

> [!TIP]
> Login et mot de passe sont dans les secrets `01-secrets_namespace-manifest.yml / secrets-minio`
```yml
MINIO_ROOT_USER: "minio"
MINIO_ROOT_PASSWORD: "MinioPassword123"
```


# Mise à jour de l'image docker

## prérequis

- minio déployé sur kubernetes via manifest

## modifications

- Modifier et tester minio avant de rebuild l'image
```bash
cd /home/<user>/deploy-infra-jobforgeek/dev/minio-jobforgeek/
```

- Editer les fichiers `Dockerfile` et les autres fichiers
- Ajout de fichiers: penser à les rajouter dans le Dockerfile avec un COPY


## tests

- Déployer l’image pour la tester
```bash
docker run -it --rm \
  --entrypoint sh \
  -p 9000:9000 -p 9001:9001 \
  -e MINIO_ROOT_USER=minio \
  -e MINIO_ROOT_PASSWORD=MinioPassword123 \
  -v /mnt/minio:/data \
  tux212/minio-jobforgeek:<version>
```

## Rebuild

- Rebuilt l’image si modification (va l'enregistrer en local)
```bash
- docker build  -t <votre_user>/minio-jobforgeek:<version> .
```

- vérification image locale
```bash
docker images
```

- Adapter le manifest minio en adaptant la version de l'image dans le manifest:
```yml
    spec:
      containers:
        - name: minio
          image: tux212/minio-jobforgeek:<version>
```


<br>
<br>
<br>
<br>
<br>
<br>
<br>
<br>
<br>
# Documentations

Voici une explication claire de ce que signifie la sortie de la commande `mc alias set`, ainsi que la différence entre l'URL de l'interface web MinIO (`http://localhost:9001`) et l'alias `myminio` que vous avez configuré.

---

## **1. Explication de `mc alias set myminio http://localhost:9000 ROOTNAME CHANGEME123`**
### **a. Que fait cette commande ?**
La commande `mc alias set myminio http://localhost:9000 XXXXX YYYYY` configure un **alias** nommé `myminio` pour interagir avec votre serveur MinIO via la ligne de commande (`mc`).

- **`myminio`** : Nom de l'alias que vous utilisez pour référencer votre serveur MinIO dans les commandes `mc`.
- **`http://localhost:9000`** : URL de l'API S3 de votre serveur MinIO (port 9000).
- **`XXXXX`** : Nom d'utilisateur root de MinIO (par défaut, souvent `minioadmin`).
- **`YYYYY`** : Mot de passe de l'utilisateur root (par défaut, souvent `minioadmin`).

### **b. Que signifie la sortie ?**
La sortie de la commande :
```
mc: Configuration written to `/tmp/.mc/config.json`. Please update your access credentials.
mc: Successfully created `/tmp/.mc/share`.
mc: Initialized share uploads `/tmp/.mc/share/uploads.json` file.
mc: Initialized share downloads `/tmp/.mc/share/downloads.json` file.
Added `myminio` successfully.
```
indique que :
- L'alias `myminio` a été ajouté avec succès.
- Les fichiers de configuration de `mc` ont été créés dans `/tmp/.mc/`.

---

## **2. Différence entre `http://localhost:9000` et `http://localhost:9001`**
- **`http://localhost:9000`** :
  - C'est l'**API S3** de MinIO.
  - Utilisé par les outils comme `mc`, `awscli`, ou vos applications pour interagir avec les buckets et objets via l'API S3.
  - **Pas une interface web** : vous ne pouvez pas y accéder via un navigateur.

- **`http://localhost:9001`** :
  - C'est la **console web** de MinIO.
  - Interface graphique pour gérer MinIO (buckets, utilisateurs, politiques, etc.).
  - Accessible via un navigateur.

---

## **3. Accéder à l'interface web MinIO avec l'alias `myminio`**
### **a. Ce que vous voulez faire**
Vous souhaitez accéder à l'interface web MinIO (`http://localhost:9001`) en utilisant l'alias `myminio`. **Ce n'est pas directement possible**, car :
- L'alias `myminio` est utilisé par la ligne de commande (`mc`), pas par le navigateur.
- L'interface web est toujours accessible via `http://localhost:9001`.

### **b. Comment utiliser l'alias `myminio` ?**
L'alias `myminio` est utilisé **uniquement avec la commande `mc`** pour interagir avec MinIO via l'API S3. Par exemple :
```bash
# Lister les buckets avec l'alias myminio
mc ls myminio/

# Copier un fichier dans un bucket
mc cp mon_fichier.txt myminio/raw-francetravail/
```
