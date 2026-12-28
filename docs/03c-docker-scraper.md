# Étape 3c : le scraper dans Docker + un rapport par crawl

## Le but
Les consignes demandent que **tout** se lance avec `docker compose up`. Avant, Mongo et Redis
tournaient dans Docker, mais le scraper se lançait à la main (venv + `scrapy crawl`).
Maintenant, le scraper est un **4e service** de `docker-compose.yml`.

## 1. Le Dockerfile : la recette de la boîte
`scraper/Dockerfile` explique à Docker comment fabriquer l'**image** du scraper :
1. partir d'une image avec Python 3.13 (`python:3.13-slim`) ;
2. installer `requirements.txt` ;
3. copier le code ;
4. au démarrage, lancer `scrapy crawl recettes`.

`scraper/.dockerignore` liste ce qu'on ne copie pas dans l'image (le `.venv`, les `.json`…).

> Image = le moule (fabriqué une fois). Conteneur = un gâteau sorti du moule (lancé à chaque
> `docker compose up`).

## 2. Le service `scraper` dans docker-compose.yml
- `build: ./scraper` : l'image est fabriquée avec notre Dockerfile (pas téléchargée comme `mongo:7`).
- `depends_on` + `service_healthy` : il **attend que Mongo et Redis soient prêts**.
- `restart: "no"` : il fait **un crawl, puis s'arrête**. Ce n'est pas un serveur : c'est normal de
  le voir `exited (0)` dans `docker compose ps -a` (0 = tout s'est bien terminé).

## 3. Le piège de `localhost`
Dans Docker, **chaque service est dans sa propre boîte**. Pour le scraper, `localhost` désigne
sa propre boîte… où il n'y a pas de Mongo ! Docker Compose crée un réseau où chaque service est
joignable par son **nom** :

| Le scraper tourne… | Adresse de Mongo | Adresse de Redis |
| --- | --- | --- |
| sur ton Mac (venv) | `mongodb://localhost:27017` | `redis://localhost:6379/0` |
| dans Docker | `mongodb://mongo:27017` | `redis://redis:6379/0` |

Ces adresses sont données par des **variables d'environnement** (`MONGO_URL`, `REDIS_URL`) que
`settings.py` lit avec `os.environ.get(...)`. Le même code marche donc dans les deux cas.

## 4. Les mots-clés
- Par défaut : les **108 mots-clés** (environ 1 600 recettes, 30 à 40 min la 1re fois).
- Les fois suivantes, grâce à Redis, seules les nouvelles recettes sont téléchargées.
- Essai rapide : `MOTS_CLES=courgette,tarte docker compose up scraper`.

## 5. Le rapport de chaque crawl
À la toute fin d'un crawl, le pipeline ajoute **un document** dans la collection
`rapports_scraping` (fonction `construire_rapport` dans `pipelines.py`) :

| Champ | Exemple |
| --- | --- |
| `debut`, `fin`, `duree_secondes` | 12:17:06, 12:17:44, 38.2 |
| `nb_mots_cles`, `pages_telechargees` | 2, 32 |
| `recettes_extraites`, `recettes_ajoutees`, `recettes_mises_a_jour`, `recettes_deja_vues` | 29, 29, 0, 1 |
| `total_recettes` | 29 |
| `erreurs` (lignes ERROR du journal) | 0 |
| `alertes` (Redis éteint, champ souvent vide…) | `[]` |
| `raison_fin` | `finished` |
| `statut` | **OK** ou **PROBLÈME** |

**PROBLÈME** si au moins une erreur, une alerte, ou un crawl qui ne s'est pas fini normalement
(par exemple arrêté avec Ctrl+C).

Pourquoi au signal `spider_closed` ? C'est le tout dernier moment du crawl : toutes les stats sont
connues, y compris les alertes calculées par `spider.closed()`.

## 6. Bonus : la majuscule des titres
`nettoyer_titre` met la **première lettre** en majuscule :
`gratin de ravioles et courgettes` → `Gratin de ravioles et courgettes`. Le reste n'est pas touché.

## Les tests
49 tests (7 de plus) : rapport OK / PROBLÈME, mots-clés depuis `MOTS_CLES`, majuscule du titre.

## À faire sur ton ordinateur
```bash
cd ~/Desktop/marmiton-search
git fetch && git checkout etape-3c-docker

# Les tests (toujours avec le venv)
cd scraper && source .venv/bin/activate && python -m pytest -q    # 49 passed
cd ..

# Essai rapide dans Docker : on vide d'abord les recettes de l'étape 3b pour tout revoir arriver
docker compose up -d mongo redis
docker compose exec redis redis-cli DEL recettes:vues
docker compose exec mongo mongosh marmiton --eval "db.recettes.drop(); db.recettes_brutes.drop()"
MOTS_CLES=courgette,tarte docker compose up --build scraper
```
`--build` fabrique l'image (1 à 2 minutes la première fois). On voit le crawl défiler, puis
`scraper-1 exited with code 0`. Ensuite, dans mongosh (`docker compose exec mongo mongosh marmiton`) :
```js
db.recettes.countDocuments()                       // 29
db.recettes.findOne({id: "22901"}).titre          // "Gratin de ravioles et courgettes"
db.rapports_scraping.find({}, {_id: 0})            // le rapport, statut "OK"
```

Le vrai lancement complet (les 108 mots-clés) : `docker compose up -d`, puis
`docker compose logs -f scraper` pour le suivre.

## Questions possibles à l'oral
- **« Pourquoi le scraper s'arrête-t-il ? »** Il fait un crawl puis s'arrête. On le relance avec
  `docker compose up scraper` ; grâce à Redis, il ne prend que les nouvelles recettes.
- **« Comment le scraper trouve-t-il Mongo dans Docker ? »** Par le nom du service (`mongo`), grâce
  au réseau créé par Docker Compose ; l'adresse est passée par la variable `MONGO_URL`.
- **« Comment savez-vous si un crawl s'est bien passé ? »** Chaque crawl écrit un rapport dans
  `rapports_scraping`, avec un statut OK / PROBLÈME, les compteurs et les alertes.
- **« Différence image / conteneur ? »** L'image est le modèle construit par le Dockerfile ; le
  conteneur est une exécution de cette image.
