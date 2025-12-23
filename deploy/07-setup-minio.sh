#!/bin/bash

# -----------------------------------------------------------------------------
# script d'initialisation de minio, à executer lorsque le pod minio est running
# -----------------------------------------------------------------------------

NAMESPACE="namespace-jobforgeek"
POD_NAME="statefulset-minio-0"
SETUP_SCRIPT="/usr/bin/setup-minio.sh"

echo "==> Attente que le pod MinIO soit prêt..."
if kubectl wait --for=condition=ready pod/$POD_NAME -n $NAMESPACE --timeout=300s; then
    echo "==> MinIO est prêt, lancement du script d'initialisation..."
    
    kubectl exec -n $NAMESPACE $POD_NAME -- sh -c "$SETUP_SCRIPT"
    
    if [ $? -eq 0 ]; then
        echo "==> Script d'initialisation exécuté avec succès !"
    else
        echo "==> Erreur lors de l'exécution du script d'initialisation"
    fi
else
    echo "==> Timeout ou problème, le pod MinIO n'est pas prêt"
fi
