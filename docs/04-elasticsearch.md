# Étape 4 : rendre les recettes cherchables avec Elasticsearch

## Le but
Après l'étape 3, les recettes propres sont rangées dans Mongo. Mais Mongo est une **armoire** : il
garde bien les recettes, il n'est pas fait pour répondre à « gratin courgette » en triant les
meilleures réponses. **Elasticsearch** est le **bibliothécaire** : c'est lui qui cherche.

L'étape 4 ajoute un petit programme, l'**indexeur**, qui recopie les recettes de l'un vers l'autre :
```
Mongo (collection recettes) ──> indexeur ──> Elasticsearch (index recettes)
```
Un **index** Elasticsearch, c'est l'équivalent d'une collection Mongo, organisé pour la recherche.

## Comment Elasticsearch cherche si vite ?
Comme l'index à la fin d'un livre. Au lieu de relire toutes les recettes, il a une liste
« mot → recettes qui le contiennent » (on dit **index inversé**) :

| Mot | Recettes |
| --- | --- |
| courget | 21369, 21864, 22983 |
| citron | 22082 |

## Le mapping : le type de chaque champ
`indexation/indexeur/mapping.py` dit à Elasticsearch quoi faire de chaque champ de
[contrats.md](contrats.md) :

| Type | Ce que ça permet | Champs |
| --- | --- | --- |
| `text` | chercher des mots | titre, ingredients, etapes, tags |
| `keyword` | filtrer sur la valeur exacte (« Dessert ») | categorie, type_plat, difficulte, cout |
| `integer`, `float`, `date` | « moins de 30 min », trier par note | temps, portions, note, nb_avis, dates |

`type_plat` a les deux : `type_plat` pour filtrer, `type_plat.texte` pour chercher.

## L'analyseur français
Avant d'être rangé, chaque texte est simplifié. Exemple avec `L'œuf et les Courgettes` :

| Étape | Résultat |
| --- | --- |
| couper en mots | `L'œuf` `et` `les` `Courgettes` |
| enlever l', d', qu'… | `œuf` `et` `les` `Courgettes` |
| minuscules | `œuf` `et` `les` `courgettes` |
| enlever les petits mots | `œuf` `courgettes` |
| enlever les accents (et œ → oe) | `oeuf` `courgettes` |
| garder la racine | `oeuf` `courget` |

La recherche tapée par l'utilisateur subit **la même chose**. Donc `courgette`, `COURGETTES` et
`courgettes` deviennent tous `courget`, et trouvent les mêmes recettes.

**Limite connue** : `pâte`, `pâtes` et `pâté` deviennent tous `pate`. Chercher « pâtes » peut donc
aussi sortir une pâte à tarte. C'est le prix à payer pour ignorer les accents et les pluriels.

## Comment travaille l'indexeur
`indexation/indexeur/indexer.py` :
1. **Au démarrage**, il crée l'index avec notre mapping, puis envoie **toutes** les recettes.
2. **Ensuite, toutes les 30 secondes**, il envoie seulement les recettes récentes, grâce à
   `date_scraping`. On peut donc chercher **pendant** que le scraper travaille encore.

Trois choses à savoir :
- **Pas de doublons** : l'`id` Marmiton sert d'identifiant du document. Envoyer deux fois la même
  recette la remplace.
- **Envoi par paquets** (`bulk`) : jusqu'à 500 recettes par requête, au lieu d'une requête chacune.
- **Il résiste aux pannes** : si Mongo ou Elasticsearch ne répond pas, il l'écrit dans son journal et
  réessaie 30 secondes plus tard. Si une recette est refusée, les autres passent quand même.

**Limite connue** : une recette supprimée de Mongo reste dans Elasticsearch. Pour repartir de zéro,
on supprime l'index (voir plus bas).

## Dans Docker
`docker-compose.yml` a un 5e service, `indexeur`. À la différence du scraper, il **ne s'arrête pas**.
Il attend que Mongo et Elasticsearch soient prêts (`service_healthy`), et Docker le relance s'il
plante (`restart: unless-stopped`).

## Les tests
21 tests dans `indexation/tests/` :
- `test_indexer.py` (5 tests) : avec un faux Mongo, sans Docker ;
- `test_elasticsearch.py` (16 tests) : avec un **vrai** Elasticsearch, car un faux ne saurait pas
  vérifier l'analyseur français. S'il est éteint, ces tests sont ignorés (`skipped`).
  Ils utilisent un index à part, `recettes_test` : tes recettes ne risquent rien.

## À faire sur ton ordinateur
Avec Docker Desktop ouvert :
```bash
cd ~/marmiton-search
docker compose up -d --build mongo elasticsearch indexeur
docker compose logs -f indexeur          # Ctrl+C pour arrêter de regarder
```
Tu dois voir `Index 'recettes' créé`, puis `… recettes cherchables dans Elasticsearch`. Le nombre
doit être le même que dans Mongo :
```bash
docker compose exec mongo mongosh marmiton --quiet --eval "db.recettes.countDocuments()"
```
Si c'est `0`, Mongo est vide : lance un petit crawl (`MOTS_CLES=courgette,tarte docker compose up scraper`).

Les tests :
```bash
source .venv/bin/activate
cd indexation
pip install -r requirements.txt
python -m pytest -q                      # "21 passed" ("5 passed, 16 skipped" si Elasticsearch est éteint)
```

**Chercher !** Ouvre ces adresses dans ton navigateur :
- le titre contient « courgette » : http://localhost:9200/recettes/_search?q=titre:courgette&pretty
- de la crème, sans taper l'accent : http://localhost:9200/recettes/_search?q=ingredients:creme&pretty
- les desserts : http://localhost:9200/recettes/_search?q=categorie:Dessert&pretty

Dans la réponse, `hits.total.value` est le nombre de recettes trouvées et `_score` dit à quel point
chacune correspond (la meilleure est en premier).

Voir le travail de l'analyseur, pratique pour l'oral :
```bash
curl "localhost:9200/recettes/_analyze?pretty" -H "Content-Type: application/json" \
     -d '{"analyzer": "francais", "text": "L'"'"'œuf et les Courgettes"}'
```

Repartir de zéro, **par exemple après avoir modifié `mapping.py`** :
```bash
docker compose up -d --build indexeur            # d'abord : reprend le nouveau code
curl -X DELETE localhost:9200/recettes           # l'indexeur recrée tout en 30 secondes maximum
```
C'est sans danger : Mongo garde toutes les recettes.

## Questions possibles à l'oral
- **« Pourquoi Elasticsearch en plus de Mongo ? »** Mongo est la source de vérité, Elasticsearch est
  spécialisé dans la recherche (pertinence, pluriels, accents). Si on perd l'index, on le refait
  depuis Mongo.
- **« C'est quoi un index inversé ? »** Une liste « mot → documents qui le contiennent », comme
  l'index à la fin d'un livre.
- **« Différence entre `text` et `keyword` ? »** `text` est découpé en mots, pour chercher ;
  `keyword` est gardé tel quel, pour filtrer.
- **« C'est quoi un analyseur ? »** Ce qui simplifie les textes (minuscules, accents, pluriels),
  à l'indexation **et** à la recherche.
- **« Comment évitez-vous les doublons ? »** L'`id` Marmiton est l'identifiant du document.
- **« Comment les nouvelles recettes arrivent-elles ? »** L'indexeur regarde Mongo toutes les
  30 secondes et envoie celles dont `date_scraping` est récente.
- **« Pourquoi ne pas écrire dans Elasticsearch directement depuis le scraper ? »** Chacun son rôle :
  si Elasticsearch est éteint, le scraper continue et l'indexeur rattrape son retard ensuite.
- **« Peut-on changer le mapping après coup ? »** On peut ajouter un champ, mais pas changer le type
  d'un champ existant : il faut recréer l'index, d'où la suppression ci-dessus.
