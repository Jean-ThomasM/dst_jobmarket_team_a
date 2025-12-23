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
# Copier les modules FastAPI et l'ETL
COPY scripts/ scripts/
COPY api/ api/

# Fournir les référentiels JSON utilisés par le silver
COPY referentiels_ft/ referentiels_ft/
# Inclure les fichiers QA nécessaires aux mappings (dim categories, etc.)
COPY qa_2/ qa_2/

# RAJOUTER D'AUTRES TRUCS
# ...

# Lancer FastAPI (main.py dans le dossier api)
CMD ["uvicorn", "api.main:api", "--host", "0.0.0.0", "--port", "8000"]
