# Étape 3b : enregistrer les recettes dans MongoDB

## Le but
Avant : les recettes finissaient dans un fichier `test1.json`. Maintenant elles vont dans **MongoDB**,
la base de données du projet (d'où l'étape 4 les enverra vers Elasticsearch).

Dans Mongo, une base `marmiton` avec **2 collections** (une collection = un ensemble de documents JSON) :
- `recettes_brutes` : les recettes **telles que le spider les donne** (traçabilité) ;
- `recettes` : les recettes **nettoyées** (étape 3a), au format de [contrats.md](contrats.md).

## Le pipeline Scrapy
Chaque recette renvoyée par le spider (`yield`) passe ensuite dans le **pipeline**
(`scraper/marmiton/pipelines.py`), comme sur un tapis roulant :
```
spider ──> recette brute ──> MongoPipeline.process_item :
                               1. enregistre la brute dans recettes_brutes
                               2. la nettoie (nettoyer() de l'étape 3a)
                               3. enregistre la propre dans recettes
                               4. note son id dans Redis ("déjà vue")
```
Le pipeline est activé dans `settings.py` (`ITEM_PIPELINES`). Il a 3 moments :
- `open_spider()` au début : connexion à Mongo, création des index, reconstruction de Redis si besoin ;
- `process_item()` pour chaque recette ;
- `close_spider()` à la fin : compte le total de recettes (`mongo/total_recettes`).

## Pas de doublons
- **Index unique** sur `id` : Mongo refuse deux documents avec le même id.
- **Upsert** (update + insert) : `replace_one({"id": ...}, recette, upsert=True)` remplace la recette
  si elle existe déjà, sinon l'ajoute. Une recette re-scrapée est donc **mise à jour**, pas dupliquée.
- Stats : `mongo/recettes_ajoutees` et `mongo/recettes_mises_a_jour`.

## Redis et Mongo travaillent ensemble
- L'id est noté dans Redis **après** l'enregistrement dans Mongo (avant, c'était juste après
  l'extraction). « Déjà vue » veut donc dire « déjà dans la base ».
- **Si Redis a perdu sa mémoire** mais que Mongo contient des recettes, le pipeline recopie tous les
  id de Mongo dans le SET Redis au démarrage (`redis/reconstruit_depuis_mongo`). Mongo est la
  source de vérité ; Redis n'est qu'une mémoire rapide.
- **Si Mongo est éteint**, le crawl s'arrête tout de suite avec un message clair :
  `Mongo injoignable … lance d'abord 'docker compose up -d mongo'`.

## Les tests
`scraper/tests/test_pipeline.py` utilise **mongomock** (un faux Mongo en mémoire, comme fakeredis
pour Redis) : les tests tournent sans Docker. 42 tests au total.

## À faire sur ton ordinateur
```bash
cd marmiton-search
git fetch && git checkout etape-3b-mongo
docker compose up -d mongo redis
docker compose exec redis redis-cli DEL recettes:vues    # on repart de zéro pour l'essai

cd scraper && source .venv/bin/activate
pip install -r requirements.txt          # installe pymongo et mongomock
python -m pytest -q                      # doit afficher "42 passed"
scrapy crawl recettes -a mots_cles=courgette,tarte
```
Plus besoin de `-O test.json` : les recettes vont dans Mongo. À la fin du bilan :
`mongo/recettes_ajoutees: 29` et `mongo/total_recettes: 29`.

Regarder les recettes dans Mongo :
```bash
cd ..
docker compose exec mongo mongosh marmiton
```
Puis, dans mongosh :
```js
db.recettes.countDocuments()                          // 29
db.recettes.findOne()                                 // une recette nettoyée
db.recettes_brutes.findOne()                          // la même, brute
db.recettes.find({temps_total: {$lte: 30}}, {titre: 1, temps_total: 1})   // moins de 30 min
exit
```

## Questions possibles à l'oral
- **« Pourquoi deux collections ? »** La brute garde la trace exacte de la source ; si on change
  une règle de nettoyage, on peut tout re-nettoyer sans re-scraper.
- **« Comment évitez-vous les doublons dans Mongo ? »** Index unique sur `id` + upsert.
- **« C'est quoi un pipeline Scrapy ? »** Le traitement que subit chaque item après le spider
  (ici : sauvegarde brute, nettoyage, sauvegarde propre, Redis).
- **« Que se passe-t-il si Redis perd ses données ? »** On le reconstruit à partir des id de Mongo.
- **« Pourquoi noter dans Redis après Mongo ? »** Pour ne jamais marquer « vue » une recette
  qui n'aurait pas été enregistrée (elle serait perdue pour toujours).
