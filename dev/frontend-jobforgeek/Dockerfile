# Étape 1 : Utiliser l’image officielle Nginx
FROM nginx:stable-alpine

# Étape 2 : Copier ton site dans le répertoire par défaut de Nginx
COPY web-app/ /usr/share/nginx/html/

# Étape 3 (optionnel) : Supprimer la config par défaut et mettre une config custom
# COPY nginx.conf /etc/nginx/nginx.conf

# Le conteneur Nginx écoute déjà sur le port 80
EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
