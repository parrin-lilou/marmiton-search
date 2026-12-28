# Étape 3c : la "recette" pour fabriquer la boîte (image) du scraper.
# Docker lit ce fichier de haut en bas.

# 1. On part d'une image qui contient déjà Python 3.13 (version "slim" = légère)
FROM python:3.13-slim

# 2. Le dossier de travail dans la boîte
WORKDIR /app

# 3. On installe les bibliothèques AVANT de copier le code : tant que requirements.txt
#    ne change pas, Docker réutilise cette étape déjà faite (plus rapide)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 4. On copie le code du scraper
COPY . .

# 5. La commande lancée au démarrage de la boîte
CMD ["scrapy", "crawl", "recettes"]
