# Étape 4 : la "recette" pour fabriquer la boîte (image) de l'indexeur.
# Même principe que scraper/Dockerfile.
FROM python:3.13-slim

WORKDIR /app

# Les bibliothèques d'abord : Docker réutilise cette étape tant que requirements.txt ne change pas
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python", "-m", "indexeur.indexer"]
