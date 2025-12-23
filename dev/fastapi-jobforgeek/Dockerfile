FROM python:3.12-slim

WORKDIR /app

# Installer dépendances système en premier (cache durable)
RUN apt-get update
RUN apt-get install -y build-essential libpq-dev
RUN rm -rf /var/lib/apt/lists/*

# Copier requirements et installer dépendances Python
COPY ./requirements.txt ./requirements.txt
RUN pip install --upgrade pip
RUN pip install --no-cache-dir -r requirements.txt
RUN rm requirements.txt

# Enfin copier le code python de fastapi
COPY ./api/main.py ./main.py

CMD ["uvicorn", "main:api", "--host", "0.0.0.0", "--port", "8000"]
