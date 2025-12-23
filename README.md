# Informations
## Vue de l'infra

[Source image => Infra Jobforgeek](documentations/Diagramme_infra.drawio.png)

![alt text](documentations/Diagramme_infra.drawio.png)


## Liens des documentations détaillées pour chaque élément du cluster

- postgres: [dev/postgres-jobforgeek/readme.md](dev/postgres-jobforgeek/readme.md)
- fastapi:  [dev/fastapi-jobforgeek/readme.md](dev/fastapi-jobforgeek/readme.md)
- frontend: [dev/frontend-jobforgeek/readme.md](dev/frontend-jobforgeek/readme.md)
- minio:   [dev/minio-jobforgeek/readme.md](dev/minio-jobforgeek/readme.md)
- ingest-ft: [dev/ingest-ft-jobforgeek/readme.md](dev/ingest-ft-jobforgeek/readme.md)
- ingest-vdr: [dev/ingest-vdr-jobforgeek/readme.md](dev/ingest-vdr-jobforgeek/readme.md)
- etl-ft: [dev/etl-ft-jobforgeek/readme.md](dev/etl-ft-jobforgeek/readme.md)
- etl-vdr: [dev/etl-vdr-jobforgeek/readme.md](dev/etl-vdr-jobforgeek/readme.md)
- airflow: [dev/airflow-jobforgeek/readme.md](dev/airflow-jobforgeek/readme.md)
- postgres-airflow: [dev/postgres-airflow-jobforgeek/readme.md](dev/postgres-airflow-jobforgeek/readme.md)


# Procédures d'installation du cluster
## Installation k3s

```bash
curl -sfL https://get.k3s.io | INSTALL_K3S_EXEC="--write-kubeconfig-mode 644" sh -
```

---
## Download du projet

- Clone de ce repo
```bash
git clone git@github.com:jan25-continu-de-job-market-team-a/deploy-infra-jobforgeek.git
```

- se placer sur la branche souhaitée
```bash
git checkout master
```

---
## Déploiement infra kubernetes

- Suivre dans l'ordre l'execution des manifests et les scripts
```bash
cd <...>/deploy-infra-jobforgeek/deploy

sudo ./00-init_system_requirements.sh;
kubectl apply -f 01-secrets_namespace-manifest.yml;
kubectl apply -f 02-postgress-manifest.yml;
kubectl apply -f 02c-postgres-schema.yml; # attendre un peu que le contener de la base postgres soit en running 1/1
kubectl apply -f 03-fastapi-manifest.yml;
kubectl apply -f 04-frontend-manifest.yml;
kubectl apply -f 05-ingress-manifest.yml;
kubectl apply -f 06-minio-manifest.yml;
sudo ./07-setup-minio.sh;
kubectl apply -f 08-ingest-francetravail-manifest.yml;
kubectl apply -f 09-ingest-villedereve-manifest.yml;
kubectl apply -f 10-etl-francetravail-manifest.yml;
kubectl apply -f 11-etl-villedereve-manifest.yml;
kubectl apply -f 12-airflow-manifest.yml;
```

## Configurer le dns local pour atteindre le site

- récuper l'ip de votre machine qui héberge le cluster

__Windows__:
  - Ouvrir le fichiers `c:\windows\system32\drivers\etc\hosts` en tant que Administrateur
  
__Linux / Mac__:
  - Editer le fichiers `/etc/hosts`

Dans les deux cas ajouter
```bash
<@ip machine hôte du cluster kubernetes> jobforgeek.local
```

## Lancement du scrapping des données et alimentation de la base postgres

> [!TIP]
> Pour limiter le temps de scrapping et le nombre d'offres récupérées pour tester le site on peut activer, dans le manifest kubernetes `08-ingest-francetravail-manifest.yml`, les options suivantes pour se limiter à un seul département et un seul type d'offre. Sinon quelques heures de scrapping vous attendent

```yml
- name: FT_TEST_MODE   # active le mode test
  value: "1"
- name: FT_TEST_ROME   # filtre sur un seul code rom
  value: "M1805"
- name: FT_ROME_FILTER # filtre sur une seule sous catégorie de code rom (ici les jobs IT)
  value: "M18"
- name: FT_DEPARTEMENTS # filtre sur un seul département
  value: "75"
```

- Se connecter sur l'interface airflow `http:/<ip_host>:30080`
```bash
#identifiant
AIRFLOW_UI_USER: "airflow"
AIRFLOW_UI_PASSWORD: "airflow"
```

- Lancer le dag `jobforgeek-dag`

![alt text](img/airflow-dag.png)

![alt text](img/airflow-run-dag.png)


> [!TIP]
> attendre la fin du workflow (c'est un peu long)

<br>
<br>
<br>

# Déploiement infra Grafana / Prometheus

## prérequis

- installer Helm
```bash
./13_get_helm.sh;
```
```
Downloading https://get.helm.sh/helm-v3.11.1-linux-amd64.tar.gz
Verifying checksum... Done.
Preparing to install helm into /usr/local/bin
helm installed into /usr/local/bin/helm
```

- installation de kube-prometheus-stack avec Helm
```bash
mkdir .kube;
kubectl config view  --raw > .kube/config && chmod 600 .kube/config;
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts;
helm repo update;
```

- déployer kube-stack-prometheus dans le Namespace monitoring Helm
```bash
helm install prometheus prometheus-community/kube-prometheus-stack --namespace monitoring --create-namespace --set grafana.service.type=NodePort --set promotheus.service.type=NodePort;
```

## Setup Prometheus

- Les CRD sont maintenant installés dans le Namespace. Vérifier avec la commande kubectl suivante :
```bash
kubectl get crds -n monitoring  | grep monitoring;
```
```
alertmanagerconfigs.monitoring.coreos.com   2025-11-07T15:12:24Z
alertmanagers.monitoring.coreos.com         2025-11-07T15:12:24Z
podmonitors.monitoring.coreos.com           2025-11-07T15:12:24Z
probes.monitoring.coreos.com                2025-11-07T15:12:24Z
prometheusagents.monitoring.coreos.com      2025-11-07T15:12:25Z
prometheuses.monitoring.coreos.com          2025-11-07T15:12:25Z
prometheusrules.monitoring.coreos.com       2025-11-07T15:12:26Z
scrapeconfigs.monitoring.coreos.com         2025-11-07T15:12:26Z
servicemonitors.monitoring.coreos.com       2025-11-07T15:12:26Z
thanosrulers.monitoring.coreos.com          2025-11-07T15:12:26Z
```

- vérifier les pods 
```bash
kubectl get pods -n monitoring;
```

- modifier le type de service de prometheus et changer le type clusterip en nodeport (- suppression, + ajout)
```bash
kubectl edit svc prometheus-kube-prometheus-prometheus -n monitoring;
```
```
-  type: ClusterIp
+  type: NodePort
```

- récuper le port de connexion à la console prometheus (ici 30261)
```bash
kubectl get svc -n monitoring | grep prometheus-kube-prometheus-prometheus;
```
```
prometheus-kube-prometheus-prometheus     NodePort    10.43.31.3      <none>        9090:30845/TCP,8080:32475/TCP   142m
```

- Se connecter à la console Prometheus
```bash
http://<ip_node>:30845
```

## Setup Grafana

- récupérer login / password
```bash
kubectl get secret --namespace monitoring prometheus-grafana -o jsonpath='{.data.admin-user}' | base64 -d;

kubectl get secret --namespace monitoring prometheus-grafana -o jsonpath='{.data.admin-password}' | base64 -d;
```

- récupérer le port afin accéder à Grafana
```bash
kubectl get svc -n monitoring | grep grafana
```
```
prometheus-grafana                        NodePort    10.43.142.15    <none>        80:30261/TCP                    141m
```

- Se connecter à la console Grafana
```bash
http://<ip_node>:30261
```

<br>
<br>
<br>

# URL des interfaces + password

- Web App `http://jobforgeek.local/`
<br><br>

- Airflow: `http:/<ip_host>:30080`
```bash
#identifiant
AIRFLOW_UI_USER: "airflow"
AIRFLOW_UI_PASSWORD: "airflow"
```
<br>

- Minio: `http://<ip_host>:30001`
```bash
#identifiant
MINIO_ROOT_USER: "minio"
MINIO_ROOT_PASSWORD: "MinioPassword123"
```
<br>

- Grafana: `http://<ip_host>>:30261`
```bash
#identifiant
Voir partie Setup Grafana.récupérer login / password
```
<br>

- Prometheus: `http://<ip_host>>:30845`


<br>
<br>
<br>

# Remise à zéro du cluster

> [!WARNING]
> ATTENTION : supprime tous les volumes temporaires, donc si vous avez plusieurs projets, à manier avec prudence !!!!!!!!


- En cas de réinstallation complète, supprimer le namespace applicatif puis les volumes persistants résiduels :

```bash
kubectl delete namespace namespace-jobforgeek;
kubectl delete pv pv-postgres pv-postgres-airflow pv-minio pv-airflow;
sudo rm -rf /mnt/minio/*;
sudo rm -rf /mnt/postgres/*;
sudo rm -rf /mnt/airflow/*;
```


- Vérifier ensuite que plus aucune ressource n’apparaît via `kubectl get pods --all-namespaces` et `kubectl get pv` avant de relancer la séquence de déploiement.
