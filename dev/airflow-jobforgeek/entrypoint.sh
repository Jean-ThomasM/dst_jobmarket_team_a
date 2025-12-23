#!/usr/bin/env bash
set -e

AIRFLOW_USER="${AIRFLOW_UI_USER}"
AIRFLOW_PASS="${AIRFLOW_UI_PASSWORD}"
MINIO_USER="${MINIO_UI_USER}"
MINIO_PASS="${MINIO_UI_PASSWORD}"
MINIO_ENDPOINT="http://service-minio.namespace-jobforgeek.svc.cluster.local:9000"
AWS_CONN_JSON=$(cat <<EOF
{
  "aws_access_key_id": "$MINIO_USER",
  "aws_secret_access_key": "$MINIO_PASS",
  "endpoint_url": "$MINIO_ENDPOINT",
  "verify": false
}
EOF
)


echo -e "\n[INFO] INITIALISATION DE LA BASE AIRFLOW (POSTGRES)"
echo -e "[running command] airflow db migrate\n"
airflow db migrate


echo -e "\n[INFO] SUPPRIMER /opt/airflow/airflow-webserver.pid SI PRÉSENT"
echo -e "[running command] rm -f /opt/airflow/airflow-webserver.pid\n"
rm -f /opt/airflow/airflow-webserver.pid


echo -e "\n[INFO] CREATION USER AIRFLOW"
echo -e "[running command] airflow users  create --role Admin --username airflow --password xxxx --email airflow@gmail.com --firstname airflow --lastname airflow\n"
airflow users create --role Admin --username "$AIRFLOW_USER" --password "$AIRFLOW_PASS" --email "$AIRFLOW_USER"@gmail.com --firstname "$AIRFLOW_USER" --lastname "$AIRFLOW_USER" || true


echo -e "\n[INFO] CREATION DES CONNEXIONS AIRFLOW"
echo -e "[running command] airflow connections add conn_ingest_api_villedereve --conn-type http --conn-host service-ingest-villedereve.namespace-jobforgeek.svc.cluster.local --conn-port 8000\n"
airflow connections add conn_ingest_api_villedereve --conn-type http --conn-host service-ingest-villedereve.namespace-jobforgeek.svc.cluster.local --conn-port 8000 || true

echo -e "[running command] airflow connections add conn_ingest_api_francetravail --conn-type http --conn-host service-ingest-francetravail.namespace-jobforgeek.svc.cluster.local --conn-port 8000\n"
airflow connections add conn_ingest_api_francetravail --conn-type http --conn-host service-ingest-francetravail.namespace-jobforgeek.svc.cluster.local --conn-port 8000 || true

echo -e "[running command] airflow connections add conn_etl_api_villedereve --conn-type http --conn-host service-etl-villedereve.namespace-jobforgeek.svc.cluster.local --conn-port 8000\n"
airflow connections add conn_etl_api_villedereve --conn-type http --conn-host service-etl-villedereve.namespace-jobforgeek.svc.cluster.local --conn-port 8000 || true

echo -e "[running command] airflow connections add conn_etl_api_francetravail --conn-type http --conn-host service-etl-francetravail.namespace-jobforgeek.svc.cluster.local --conn-port 8000\n"
airflow connections add conn_etl_api_francetravail --conn-type http --conn-host service-etl-francetravail.namespace-jobforgeek.svc.cluster.local --conn-port 8000 || true

echo -e "[running command] airflow connections add conn_datalake_minio --conn-type aws --conn-extra '{"aws_access_key_id": "minio", "aws_secret_access_key": "xxxx", "endpoint_url": "http://service-minio.namespace-jobforgeek.svc.cluster.local:9000", "verify": false}'\n"
airflow connections add conn_datalake_minio --conn-type aws --conn-extra "$AWS_CONN_JSON" || true


echo -e "\n[INFO] DÉMARRAGE DU SCHEDULER AIRFLOW"
echo -e "[running command] airflow scheduler &\n"
airflow scheduler &


echo -e "\n[INFO] DÉMARRAGE DU PROCESSUS DE SCAN DES DAGS"
echo -e "[running command] airflow dag-processor &\n"
airflow dag-processor &


echo -e "\n[INFO] DÉMARRAGE DU WEBSERVER AIRFLOW SUR LE PORT 8080"
echo -e "[running command] airflow api-server -p 8080\n"
#airflow api-server -p 8080 # version > 3.0
airflow webserver -p 8080