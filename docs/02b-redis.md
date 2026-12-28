# Étape 2b : Redis, la mémoire des recettes déjà vues

## Le problème
Scrapy évite les doublons **pendant** un crawl, mais il oublie tout à la fin. Si on relance le
scraper demain pour récupérer les nouvelles recettes, il re-télécharge les ~1 500 anciennes :
c'est lent, et pas poli pour Marmiton.

## L'idée : un carnet dans Redis
On garde la liste des recettes déjà récupérées dans **Redis**, qui la conserve entre deux
lancements (et même après un redémarrage, grâce à `--appendonly yes` dans `docker-compose.yml`).

```
page de résultats ──> lien "..._11173.aspx" ──> Redis : 11173 déjà vu ?
                                                   ├── oui → on saute (recettes/deja_vues +1)
                                                   └── non → on télécharge la fiche
                                                             → extraction OK → Redis : on note 11173
```

- Structure Redis : un **SET** (ensemble, pas de doublons possibles) nommé `recettes:vues`.
- `SISMEMBER recettes:vues 11173` : « est-il dedans ? » ; `SADD recettes:vues 11173` : « ajoute-le ».
- Les **pages de résultats** sont toujours revisitées : c'est là qu'apparaissent les nouvelles recettes.

## Deux choix à savoir expliquer
- **On note l'id (11173), pas l'URL.** L'id est unique et stable, même si Marmiton change le
  titre dans l'adresse.
- **On note la recette APRÈS une extraction réussie.** *(Depuis l'étape 3b : après son enregistrement dans Mongo.)* Une recette en erreur (404, JSON-LD absent)
  n'est pas notée : elle sera **retentée** au prochain lancement.

## Et si Redis est éteint ?
Le spider vérifie Redis au démarrage (`PING`). S'il ne répond pas, il **continue quand même**,
mais sans mémoire (tout est re-téléchargé), et il le signale : `alertes/redis_indisponible` +
une ligne ERROR dans les logs. Le scraping n'est jamais bloqué par Redis.

> Si les données de Redis sont perdues, le carnet est reconstruit automatiquement à partir des
> id présents dans Mongo (étape 3b).

## Bonus : alerte « champ souvent vide »
La difficulté et le coût sont lus avec des **sélecteurs CSS** (fragiles). Pour chaque recette où
ils sont vides, on compte `champs_manquants/difficulte` (ou `cout`). À la fin du crawl, si plus de
**50 %** des recettes n'en ont pas, on lève une alerte `alertes/champ_souvent_vide/...` : le
sélecteur ne marche sûrement plus.

## Fichiers modifiés
- `scraper/marmiton/spiders/recettes.py` : `deja_vue()`, `marquer_vue()`, vérification Redis dans
  `start()`, alerte dans `closed()` (fonction appelée par Scrapy à la fin du crawl).
- `scraper/marmiton/settings.py` : `REDIS_URL` (adresse de Redis) et `SEUIL_ALERTE_CHAMP_MANQUANT`.
- `scraper/requirements.txt` : `redis` (le client Python) et `fakeredis` (un faux Redis pour les tests).
- `scraper/tests/test_spider.py` : 5 nouveaux tests (11 au total), qui tournent **sans Docker**
  grâce à `fakeredis`.

## À faire sur ton ordinateur
```bash
cd marmiton-search
git fetch && git checkout etape-2b-redis
docker compose up -d redis              # démarre seulement Redis

cd scraper
source .venv/bin/activate
pip install -r requirements.txt         # installe redis et fakeredis
python -m pytest -q                     # doit afficher "11 passed"

# 1er lancement : récupère les recettes et les note dans Redis
scrapy crawl recettes -a mots_cles=courgette,tarte -O test1.json
# 2e lancement juste après : 0 recette téléchargée, recettes/deja_vues = 29
scrapy crawl recettes -a mots_cles=courgette,tarte -O test2.json
```
Regarder le carnet dans Redis :
```bash
docker compose exec redis redis-cli SCARD recettes:vues           # combien de recettes vues
docker compose exec redis redis-cli SISMEMBER recettes:vues 11173 # 1 = vue, 0 = pas vue
docker compose exec redis redis-cli DEL recettes:vues             # tout oublier (pour la démo)
```

## Questions possibles à l'oral
- **« Comment évitez-vous de re-scraper les mêmes recettes ? »** Un SET Redis `recettes:vues`
  contient les id déjà récupérés ; avant de télécharger une fiche, on vérifie avec `SISMEMBER`.
- **« Pourquoi Redis et pas un fichier ou Mongo ? »** Redis est en mémoire, donc très rapide pour
  des milliers de petites questions « déjà vu ? », et le SET gère les doublons tout seul.
- **« Pourquoi noter après l'extraction et pas avant ? »** Pour qu'une recette en erreur soit
  retentée la fois suivante au lieu d'être perdue.
- **« Que se passe-t-il si Redis tombe ? »** Le scraper continue sans mémoire et lève une alerte.
- **« Comment le scraper est-il alimenté en continu ? »** On peut le relancer régulièrement : grâce
  à Redis, chaque lancement ne récupère que les nouvelles recettes.
