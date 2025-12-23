# Prérequis Déploiement contener etl villedereve

```bash
cd <...>/deploy-infra-jobforgeek/deploy

sudo ./0-init_system_requirements.sh

kubectl apply -f 1-secrets_namespace-manifest.yml
```

# Déploiement

- Déploiement etl fr
```bash
cd <...>/deploy-infra-jobforgeek/deploy

kubectl apply -f 11-etl-villedereve-manifest.yml
```

- Vérification déploiement
```bash
kubectl get all,secrets,pv,pvc,namespace -n namespace-jobforgeek
```

- Inspecter les logs
```bash
kubectl logs pod/statefulset-etl-villedereve-0 -n namespace-jobforgeek
```

- pour tester l'api servant le conterner etl à partir de votre poste en local sans modifier les manifest, executer un port forward du service `service-etl-villedereve`

- exposer l'api du contener sur toutes les interfaces
```bash
kubectl port-forward service/service-etl-villedereve 8001:8000 -n namespace-jobforgeek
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
| /run-etl-villedereve| lancement de la récupération des données villedereve dans minio + transformation des données + chargement des données transformées dans la base postgres |
| /run-etl-villedereve-city-score | Récupération des statistique complémentaire des villes depuis minio + transformation + chargement dans postgres |


