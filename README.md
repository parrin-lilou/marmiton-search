# Marmiton Search

Moteur de recherche de recettes de cuisine, alimenté en continu par des données scrapées sur
[Marmiton](https://www.marmiton.org). Projet Data Engineering E4 DSIA 2026-2027 (binôme).

## Le parcours d'une recette

```
Marmiton ──> Scrapy ──> MongoDB ──> Elasticsearch ──> API FastAPI ──> Interface web
               │       (brut +      (index de          │
               │       nettoyé)     recherche)         │
               └──── Redis (URLs déjà vues)    Redis (cache des recherches)
```

| Brique | Rôle |
| --- | --- |
| Scrapy | Télécharge les pages de recettes sur Marmiton |
| MongoDB | Stocke la donnée de référence : version brute et version nettoyée |
| Elasticsearch | Rend les recettes cherchables (texte libre, filtres, fautes de frappe…) |
| Redis | Retient les URLs déjà scrapées + met en cache les recherches |
| API FastAPI | Reçoit les recherches de l'interface et interroge Elasticsearch |
| Interface | Barre de recherche, résultats, filtres avec compteurs |
| Docker Compose | Lance tout avec `docker compose up` |

## Lancer le projet

Prérequis : [Docker Desktop](https://www.docker.com/products/docker-desktop/) installé et démarré.

```bash
git clone https://github.com/parrin-lilou/marmiton-search.git
cd marmiton-search
docker compose up -d          # démarre les services en arrière-plan (et lance un crawl)
docker compose ps             # vérifie qu'ils sont "healthy"
docker compose logs -f scraper   # suit le crawl (Ctrl+C pour arrêter de regarder)
docker compose logs -f indexeur  # suit l'arrivée des recettes dans Elasticsearch
```

Le premier crawl prend les 108 mots-clés (environ 1 600 recettes, 30 à 40 minutes).
Pour un essai rapide : `MOTS_CLES=courgette,tarte docker compose up scraper`.

Dès que des recettes arrivent, on peut chercher dedans depuis le navigateur :
- avec l'interface : **http://localhost:8080**
- avec l'API : http://localhost:8000/recherche?q=courgette (page d'essai : http://localhost:8000/docs)
- directement dans Elasticsearch : http://localhost:9200/recettes/_search?q=titre:courgettes&pretty

## Avancement

| Étape | Contenu | Explications |
| --- | --- | --- |
| 1 | Mongo, Redis, Elasticsearch avec Docker | [docs/01-docker.md](docs/01-docker.md) |
| 2 | Scraper Marmiton + mémoire Redis | [docs/02-scraper.md](docs/02-scraper.md), [docs/02b-redis.md](docs/02b-redis.md) |
| 3 | Nettoyage et stockage Mongo | [docs/03a-nettoyage.md](docs/03a-nettoyage.md), [docs/03b-mongo.md](docs/03b-mongo.md), [docs/03c-docker-scraper.md](docs/03c-docker-scraper.md), format : [docs/contrats.md](docs/contrats.md) |
| 4 | Indexation Elasticsearch | [docs/04-elasticsearch.md](docs/04-elasticsearch.md) |
| 5 | API et cache Redis | [docs/05-api.md](docs/05-api.md) |
| 6 | Interface web | [docs/06a-interface.md](docs/06a-interface.md), [docs/06b-filtres.md](docs/06b-filtres.md), [docs/06c-fiche.md](docs/06c-fiche.md), [docs/06d-similaires.md](docs/06d-similaires.md) |
| 7 | Tolérance aux fautes et recettes similaires | [docs/07-recherche-avancee.md](docs/07-recherche-avancee.md) |
