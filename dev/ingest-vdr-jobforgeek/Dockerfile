FROM python:3.12.3-slim

# Définir le répertoire de travail
WORKDIR /app

# Installer dépendances système en premier (cache durable)
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl fonts-liberation libasound2 \
    libatk1.0-0 libatk-bridge2.0-0 libcups2 libdbus-1-3 \
    libdrm2 libgtk-3-0 libnss3 libx11-6 libx11-xcb1 libxcb1 \
    libxcomposite1 libxdamage1 libxext6 libxfixes3 libxkbcommon0 \
    libxrandr2 libwayland-client0 libwayland-cursor0 \
    libxshmfence1 libglib2.0-0 libxrender1 libgbm1
RUN rm -rf /var/lib/apt/lists/*

# Copier requirements et installer dépendances Python
COPY ./requirements.txt ./requirements.txt
RUN pip install --upgrade pip
RUN pip install --no-cache-dir -r requirements.txt
RUN rm requirements.txt

# copier le code python de fastapi + les scripts ingest
COPY scripts/ scripts/
COPY api/ api/

# Installation de Playwright
RUN python -m playwright install --with-deps chromium

# Lancer FastAPI (main.py dans le dossier api)
CMD ["uvicorn", "api.main:api", "--host", "0.0.0.0", "--port", "8000"]