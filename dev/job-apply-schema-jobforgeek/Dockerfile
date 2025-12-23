FROM postgres:15-alpine

# Copy the 2 SQL scripts in the image
COPY db-jobforgeek-schema.sql /schema/
COPY coderome-data.sql       /schema/

# Script d'exécution : d'abord le schéma, ensuite les données CodeROME
ENTRYPOINT ["sh", "-c", "\
  echo 'Waiting for Postgres on service-postgres:5432...' ; \
  until pg_isready -h service-postgres -p 5432 -U postgres -d db_jobforgeek >/dev/null 2>&1; do \
    echo 'Postgres not ready yet, retrying in 3s...' ; \
    sleep 3 ; \
  done ; \
  echo 'Postgres is ready, applying main schema...' ; \
  echo 'Applying main schema...' && \
  psql -h service-postgres -U postgres -d db_jobforgeek -f /schema/db-jobforgeek-schema.sql && \
  echo 'Applying CodeROME data...' && \
  psql -h service-postgres -U postgres -d db_jobforgeek -f /schema/coderome-data.sql \
  echo 'Schema + CodeROME applied successfully.' \
"]
