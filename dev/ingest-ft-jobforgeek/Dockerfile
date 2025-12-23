FROM python:3.12.3-slim

# Définir le répertoire de travail
WORKDIR /app

# Installer dépendances système en premier (cache durable)
RUN apt-get update
RUN rm -rf /var/lib/apt/lists/*

# Copier requirements et installer dépendances Python
COPY ./requirements.txt ./requirements.txt
RUN pip install --upgrade pip
RUN pip install --no-cache-dir -r requirements.txt
RUN rm requirements.txt


# copier le code python de fastapi + les scripts ingest
COPY scripts/ scripts/
COPY api/ api/

# copier les données nécessaires aux requêtes FT (CSV, etc.)
COPY datas_for_request_ft/ datas_for_request_ft/

# RAJOUTER D'AUTRES TRUCS
# ...

# Lancer FastAPI (main.py dans le dossier api)
CMD ["uvicorn", "api.main:api", "--host", "0.0.0.0", "--port", "8000"]
