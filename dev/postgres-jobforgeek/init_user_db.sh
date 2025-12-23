#!/usr/bin/env bash


# 1. Le rôle 'postgres' est créé automatiquement par l'image Docker (pas besoin de le créer)
# mais on peut définir son mot de passe via POSTGRES_PASSWORD (passé au runtime).
# 2. Création de l'utilisateur jobuser
# 3. Création de la base db_jobforgeek
# 4. Autorisations sur la base

set -e

# Vérifier que la variable est bien passée
if [ -z "$JOBUSER_PASSWORD" ]; then
	echo "[Error]: JOBUSER_PASSWORD variable not defined"
	exit 1
elif [ -z "$POSTGRES_USER" ]; then
	echo "[Error]: POSTGRES_USER variable not defined"
	exit 1
elif [ -z "$POSTGRES_DB" ]; then
	echo "[Error]: POSTGRES_DB variable not defined"
	exit 1
else
  echo "[Ok]: All variable are defined (JOBUSER_PASSWORD, POSTGRES_USER, POSTGRES_DB)"
  echo "[GO]: Initializing 'jobuser' role and 'db_jobforgeek' database"
fi

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
	CREATE USER jobuser WITH PASSWORD '${JOBUSER_PASSWORD}';
	CREATE DATABASE db_jobforgeek OWNER jobuser;
	GRANT ALL PRIVILEGES ON DATABASE db_jobforgeek TO jobuser;
	GRANT USAGE ON SCHEMA public TO jobuser;
	GRANT SELECT ON ALL TABLES IN SCHEMA public TO jobuser;
	ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO jobuser;
EOSQL
