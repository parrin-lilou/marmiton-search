# Réglages du scraper. Objectif : être POLI avec Marmiton pour ne pas se faire bloquer.

import os

BOT_NAME = "marmiton"
SPIDER_MODULES = ["marmiton.spiders"]

# Respecter le fichier robots.txt du site (les règles que Marmiton donne aux robots)
ROBOTSTXT_OBEY = True

# Pas plus de 2 pages téléchargées en même temps sur Marmiton
CONCURRENT_REQUESTS_PER_DOMAIN = 2
# Attendre ~1 seconde entre deux pages (Scrapy fait varier entre 0,5 et 1,5 s)
DOWNLOAD_DELAY = 1
DOWNLOAD_DELAY_JITTER = 0.5  # ± 50 % de variation au hasard, pour ne pas avoir un rythme de robot

# AutoThrottle : si le site répond lentement, Scrapy ralentit tout seul
AUTOTHROTTLE_ENABLED = True
AUTOTHROTTLE_START_DELAY = 1
AUTOTHROTTLE_MAX_DELAY = 30

# Erreurs temporaires : on réessaie jusqu'à 3 fois
# 429 = "trop de requêtes", 5xx = le serveur a un souci passager
RETRY_ENABLED = True
RETRY_TIMES = 3
RETRY_HTTP_CODES = [429, 500, 502, 503, 504, 408]

# Un User-Agent (l'identité du navigateur) différent tiré au hasard à chaque requête
DOWNLOADER_MIDDLEWARES = {
    "scrapy.downloadermiddlewares.useragent.UserAgentMiddleware": None,
    "marmiton.middlewares.RandomUserAgentMiddleware": 400,
}

# Fichier de sortie en UTF-8 (pour garder les accents lisibles)
FEED_EXPORT_ENCODING = "utf-8"
LOG_LEVEL = "INFO"

# Redis : mémoire des recettes déjà vues entre deux lancements.
# Sur ton ordinateur : localhost. Dans Docker (étape 3), on passera REDIS_URL=redis://redis:6379/0
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

# Alerte si un champ lu en CSS (difficulté, coût) est vide pour plus de 50 % des recettes
SEUIL_ALERTE_CHAMP_MANQUANT = 0.5

# MongoDB : où on enregistre les recettes (brutes + nettoyées). Voir marmiton/pipelines.py
# Sur ton ordinateur : localhost. Dans Docker (étape 3c) : MONGO_URL=mongodb://mongo:27017
MONGO_URL = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
MONGO_BASE = "marmiton"

# Chaque recette renvoyée par le spider passe dans ce pipeline (le nombre = l'ordre)
ITEM_PIPELINES = {
    "marmiton.pipelines.MongoPipeline": 300,
}
