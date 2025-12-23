# Dockerfile
FROM quay.io/minio/minio

# Copier les fichiers de politiques
COPY policies/ /policies/

# Copier le script d'initialisation
COPY setup-minio.sh /usr/bin/setup-minio.sh

# Donner les droits d’exécution au script
RUN chmod +x /usr/bin/setup-minio.sh
