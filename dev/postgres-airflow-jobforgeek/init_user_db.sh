#!/usr/bin/env bash

set -e

# Vérifier que la variable est bien passée
if [ -z "$AIRFLOWUSER_PASSWORD" ]; then
    echo "[Error]: AIRFLOWUSER_PASSWORD variable not defined"
    exit 1
elif [ -z "$POSTGRES_USER" ]; then
    echo "[Error]: POSTGRES_USER variable not defined"
    exit 1
elif [ -z "$POSTGRES_DB" ]; then
    echo "[Error]: POSTGRES_DB variable not defined"
    exit 1
else
    echo "[Ok]: All variables are defined (AIRFLOWUSER_PASSWORD, POSTGRES_USER, POSTGRES_DB)"
    echo "[GO]: Initializing 'airflowuser' role and 'db_airflow' database"
fi

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "postgres" <<-EOSQL
	CREATE USER airflowuser WITH PASSWORD '${AIRFLOWUSER_PASSWORD}';
	CREATE DATABASE db_airflow OWNER airflowuser;
	GRANT ALL PRIVILEGES ON DATABASE db_airflow TO airflowuser;
EOSQL



# Connecter à db_airflow pour configurer les privilèges sur les tables futures
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO airflowuser;
    ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO airflowuser;
EOSQL

echo "[Done]: 'airflowuser' and '$POSTGRES_DB' are ready!"