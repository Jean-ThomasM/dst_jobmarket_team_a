# Prérequis Déploiement contener ingest villedereve

```bash
cd <...>/deploy-infra-jobforgeek/deploy

sudo ./0-init_system_requirements.sh

kubectl apply -f 1-secrets_namespace-manifest.yml
```

# Déploiement

- Déploiement ingest fr
```bash
cd <...>/deploy-infra-jobforgeek/deploy

kubectl apply -f 09-ingest-villedereve-manifest.yml
```

- Vérification déploiement
```bash
kubectl get all,secrets,pv,pvc,namespace -n namespace-jobforgeek
```

- Inspecter les logs
```bash
kubectl logs pod/statefulset-ingest-villedereve-0 -n namespace-jobforgeek
```

- pour tester l'api servant le conterner ingest à partir de votre poste en local sans modifier les manifest, executer un port forward du service `service-ingest-villedereve`

- exposer l'api du contener sur toutes les interfaces
```bash
kubectl port-forward service/service-ingest-villedereve 8001:8000 -n namespace-jobforgeek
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
| /run-ingest-villedereve| lancement du scraping des données villedereve |
| /run_ingest_villedereve_city(city_id: str)| lancement du scraping des données complémentaires d'une ville donnée. |
