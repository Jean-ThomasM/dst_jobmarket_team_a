#!/bin/sh

echo -e "\n[WAIT FOR MINIO]"
until curl -s http://localhost:9000/minio/health/live; do
  echo "waiting..."
  sleep 2
done


echo -e "\n[CURL MINIO]:\ncurl -i http://localhost:9000/minio/health/live"
curl -i http://localhost:9000/minio/health/live



# # Configurer l'alias mc une fois que MinIO est prêt
# # l'alias s'utilise ensuite pour interagir avec mio via l'api S3
# # Exemple: copier un fichier local vers un bucket : mc cp mon_fichier.txt alias_minio_jobforgeek/mon-nouveau-bucket/
# # Exemple: Lister les objets dans un bucket: mc ls alias_minio_jobforgeek/mon-nouveau-bucket/
echo -e "\n[Create API S3 alias alias_minio_jobforgeek] "
mc alias set alias_minio_jobforgeek http://localhost:9000 $MINIO_ROOT_USER $MINIO_ROOT_PASSWORD

echo -e "\n[List alias]"
mc alias list

# Créer les buckets
echo -e "\n[Create buckets raw-francetravail, logs-francetravail, done-francetravail, raw-villedereve]"
mc mb alias_minio_jobforgeek/raw-francetravail  || echo "bucket raw-francetravail already exists"
mc mb alias_minio_jobforgeek/logs-francetravail || echo "bucket logs-francetravail already exists"
mc mb alias_minio_jobforgeek/done-francetravail || echo "bucket done-francetravail already exists"
mc mb alias_minio_jobforgeek/raw-villedereve    || echo "bucket raw-villedereve already exists"

echo -e "\n[List buckets]"
mc ls alias_minio_jobforgeek/

# Créer les utilisateurs
echo -e "\n[Create user ingestion_user, etl_user]"
mc admin user add alias_minio_jobforgeek ingestion_user mot_de_passe_ingestion
mc admin user add alias_minio_jobforgeek etl_user       mot_de_passe_etl

# # Créer et appliquer les politiques pour raw-francetravail et raw-villedereve
echo -e "\n[Create policy ingestion-policy-francetravail, etl-policy-francetravail]"
mc admin policy create alias_minio_jobforgeek ingestion-policy-francetravail /policies/ingestion-policy-francetravail.json
mc admin policy create alias_minio_jobforgeek etl-policy-francetravail       /policies/etl-policy-francetravail.json

echo -e "\n[Create policy ingestion-policy-villedereve, etl-policy-villedereve]"
mc admin policy create alias_minio_jobforgeek ingestion-policy-villedereve   /policies/ingestion-policy-villedereve.json
mc admin policy create alias_minio_jobforgeek etl-policy-villedereve         /policies/etl-policy-villedereve.json

echo -e "\n[List policy owned by alias_minio_jobforgeek]"
mc admin policy ls alias_minio_jobforgeek

# # Créer et appliquer les politiques au utilisateurs ingestion_user et etl_user
echo -e "\n[Attach policy ingestion-policy-francetravail to ingestion_user]"
mc admin policy attach alias_minio_jobforgeek ingestion-policy-francetravail --user ingestion_user

echo -e "\n[Attach policy etl-policy-francetravail to etl_user]"
mc admin policy attach alias_minio_jobforgeek etl-policy-francetravail       --user etl_user

echo -e "\n[Attach policy ingestion-policy-villedereve to ingestion_user]"
mc admin policy attach alias_minio_jobforgeek ingestion-policy-villedereve   --user ingestion_user

echo -e "\n[Attach policy etl-policy-villedereve to etl_user]"
mc admin policy attach alias_minio_jobforgeek etl-policy-villedereve         --user etl_user

echo -e "\n[Check attached policy to alias alias_minio_jobforgeek]"
mc admin policy ls alias_minio_jobforgeek

echo -e "\n[Details of policy ingestion-policy-francetravail]"
mc admin policy info alias_minio_jobforgeek ingestion-policy-francetravail

echo -e "\n[Details of policy ingestion-policy-villedereve]"
mc admin policy info alias_minio_jobforgeek ingestion-policy-villedereve

echo -e "\n[Details of policy etl-policy-francetravail]"
mc admin policy info alias_minio_jobforgeek etl-policy-francetravail

echo -e "\n[Details of policy etl-policy-villedereve]"
mc admin policy info alias_minio_jobforgeek etl-policy-villedereve
