# Utiliser l'image officielle PostgreSQL 17
FROM docker.io/library/postgres:17

# Copier les scripts d'initialisation
COPY init_user_db.sh /docker-entrypoint-initdb.d/

# Définir les permissions correctes
RUN chown -R postgres:postgres /docker-entrypoint-initdb.d/ && \
    chmod -R 755 /docker-entrypoint-initdb.d/
