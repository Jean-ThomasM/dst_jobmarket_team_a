# Prérequis Déploiement etl francetravail

```bash
cd <...>/deploy-infra-jobforgeek/deploy

sudo ./0-init_system_requirements.sh

kubectl apply -f 1-secrets_namespace-manifest.yml
```

# Déploiement

- Déploiement etl fr
```bash
cd <...>/deploy-infra-jobforgeek/deploy

kubectl apply -f 10-etl-francetravail-manifest.yml
```

- Vérification déploiement
```bash
kubectl get all,secrets,pv,pvc,namespace -n namespace-jobforgeek
```

- Inspecter les logs
```bash
kubectl logs pod/statefulset-etl-francetravail-0 -n namespace-jobforgeek
```

- pour tester l'api servant le conterner etl à partir de votre poste en local sans modifier les manifest, executer un port forward du service `service-etl-francetravail`

- exposer l'api du contener sur toutes les interfaces
```bash
kubectl port-forward service/service-etl-francetravail 8001:8000 -n namespace-jobforgeek
```

- dans le navigateur tester l'api
```bash
https:localhost:8001
```

# Liste des endpoints


| ENDPOINT | DESCRIPTION |
| :--- | :---- |
| /health-api | test la santé de l'api |
| /test-run-script | test pour lancer un script |
| /run-etl-francetravail| lancement de la récupération des données francetravail dans minio + transformation des données |
| /run-load-postgres-francetravail | chargement des données transformées dans la base postgres |













