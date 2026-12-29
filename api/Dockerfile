# Étape 5 : la "recette" pour fabriquer la boîte (image) de l'API.
# Même principe que scraper/Dockerfile et indexation/Dockerfile.
FROM python:3.13-slim

WORKDIR /app

# Les bibliothèques d'abord : Docker réutilise cette étape tant que requirements.txt ne change pas
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# uvicorn = le serveur web qui fait tourner l'API.
# 0.0.0.0 = accepter les appels venus de l'extérieur de la boîte (donc de ton navigateur)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
