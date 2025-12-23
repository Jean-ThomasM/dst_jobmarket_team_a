#!/bin/bash

# -----------------------------------------------------------------------------
# Script de création des répertoires prérequis au déploiement du cluster k3s
# -----------------------------------------------------------------------------

echo -e "\n-> Création rep /mnt/minio"
sudo mkdir -p /mnt/minio/
sudo chown root:root /mnt/minio/

echo -e "\n-> Création rep /mnt/postgres/airflow"
sudo mkdir -p /mnt/postgres/airflow
sudo chown 999:999 /mnt/postgres/airflow

echo -e "\n-> Création rep /mnt/postgres/postgres"
sudo mkdir -p /mnt/postgres/postgres
chown 999:999 /mnt/postgres/postgres

echo -e "\n-> Création rep /mnt/airflow/dags, /mnt/airflow/plugins, /mnt/airflow/logs"
sudo mkdir -p /mnt/airflow/dags /mnt/airflow/plugins /mnt/airflow/logs
sudo chown 50000:50000 /mnt/airflow /mnt/airflow/dags /mnt/airflow/plugins /mnt/airflow/logs

echo -e "\n-> Déplacement des dags vers le volume persistant de airflow"
sudo cp -p ../dev/airflow-jobforgeek/dags/* /mnt/airflow/dags/

echo -e "\n-> Positionnement des droits d'execution + utilisateurs / groupes sur les dags"
sudo chown 50000:50000 /mnt/airflow/dags/*
sudo chmod +x /mnt/airflow/dags/*
