# Étape 5 : l'API, le guichet du moteur de recherche

## Le but
Après l'étape 4, Elasticsearch sait chercher. Mais il parle une langue compliquée, et on ne veut pas
que n'importe quelle page web lui parle directement. On ajoute donc un **guichet** : l'**API**.
```
Interface ──"courgette, facile"──> API ──requête compliquée──> Elasticsearch
          <──── réponse simple ───     <──── réponse brute ───
                                    │
                                    └── Redis : « on m'a déjà posé cette question ? »
```
**API** = un programme qui attend des questions à des adresses précises et répond en **JSON**
(du texte organisé, facile à lire pour un autre programme). Elle est écrite avec **FastAPI**.

## Les deux adresses
Elles suivent exactement [contrats.md](contrats.md) :

| Adresse | Réponse |
| --- | --- |
| `GET /recherche?q=courgette&difficulte=Facile` | les recettes trouvées, leur nombre, les compteurs des filtres |
| `GET /recettes/22983` | la fiche complète d'une recette |

Ce qui suit le `?`, ce sont les **paramètres**, séparés par des `&`.

## Ce qui se passe quand on cherche « courgette »
1. FastAPI **vérifie** la demande. `page=0` ou un tri inconnu → erreur **422** avec une explication.
2. L'API regarde dans **Redis** : même recherche il y a moins de 10 minutes ? Si oui, elle répond
   tout de suite (`depuis_cache: true`).
3. Sinon, elle interroge **Elasticsearch**, met la réponse en forme, la garde dans Redis et répond.

## Les fichiers (dossier `api/app/`)

| Fichier | Rôle |
| --- | --- |
| `main.py` | les deux adresses : c'est par là qu'il faut commencer à lire |
| `recherche.py` | traduit la recherche en requête Elasticsearch, et la réponse en retour |
| `cache.py` | lit et écrit dans Redis |
| `modeles.py` | la forme des réponses, recopiée du contrat |

## Comment on cherche les mots
- **Tous** les mots doivent être présents : « courgette chèvre » ne donne pas toutes les courgettes.
  Mais ils peuvent être dans des champs différents (un dans le titre, l'autre dans les ingrédients).
- Tous les champs ne se valent pas : le **titre** compte 3 fois plus que les ingrédients, les **tags**
  et le **type de plat** 2 fois plus.
- On ne cherche **pas dans les étapes** : « four » ramènerait presque toutes les recettes.

**Limites connues** : « soupe » trouve aussi les recettes avec « 2 cuillères à **soupe** » (plus bas
dans la liste). Les fautes de frappe (« corgette »), elles, sont gérées depuis l'[étape 7](07-recherche-avancee.md).

## Le point délicat : les compteurs
À gauche de l'écran : `☑ Facile (6)  ☐ Très facile (9)`. Si on cochait « Facile » et qu'on comptait
seulement les recettes affichées, « Très facile » tomberait à 0 et disparaîtrait : impossible de
cocher une 2e case. Donc le compteur d'un filtre tient compte de **tous les autres filtres, mais pas
de lui-même**.

Avec Elasticsearch, on le fait en **une seule** requête :
- `aggs` (agrégations) compte les recettes par valeur, avec les autres filtres seulement ;
- `post_filter` applique les cases cochées aux résultats, **après** le calcul des compteurs.

## Le cache Redis
- **Clé** = les paramètres **triés** : `?q=tarte&cout=Moyen` et `?cout=Moyen&q=tarte` donnent la même.
- **Durée de vie** : 10 minutes, puis Redis efface la réponse tout seul. Une nouvelle recette peut
  donc mettre jusqu'à 10 minutes à apparaître dans une recherche déjà faite.
- Une recherche **sans résultat n'est pas gardée** : sinon, au premier lancement, elle resterait vide
  10 minutes alors que les recettes arrivent.

Redis contient aussi le carnet du scraper (`recettes:vues`). Nos clés commencent par `recherche:`,
donc rien ne se mélange. ⚠️ Ne lance pas `FLUSHALL` : cela effacerait aussi le carnet.

## Si un service est éteint

| Éteint | Résultat |
| --- | --- |
| Redis | tout marche, simplement sans cache |
| Elasticsearch | erreur **503** « Elasticsearch ne répond pas » (sauf si la réponse est dans le cache) |
| Mongo | aucun effet : l'API ne lui parle pas |

## À faire sur ton ordinateur
Avec Docker Desktop ouvert :
```bash
cd ~/marmiton-search
docker compose up -d --build mongo redis elasticsearch indexeur api
docker compose ps                        # attends "healthy" pour api
```

**Essaye !** Dans ton navigateur :
- http://localhost:8000/docs : une page fabriquée **automatiquement** par FastAPI, pour tester sans
  écrire de code. Clique sur `GET /recherche`, `Try it out`, remplis `q`, puis `Execute` ;
- http://localhost:8000/recherche?q=courgette : recharge la page, `depuis_cache` (tout à la fin)
  passe à `true` ;
- http://localhost:8000/recherche?q=tarte&difficulte=Facile&temps_max=60&tri=note_desc

Si `total` vaut `0`, il n'y a pas encore de recettes : lance un petit crawl
(`MOTS_CLES=courgette,tarte docker compose up scraper`).

Regarder le cache :
```bash
docker compose exec redis redis-cli --scan --pattern 'recherche:*'      # les recherches gardées
docker compose exec redis redis-cli TTL 'recherche:page=1&q=courgette&taille=20&tri=pertinence'   # secondes restantes
```

Les tests :
```bash
source .venv/bin/activate
cd api
pip install -r requirements.txt
python -m pytest -q                      # tout doit être "passed" (beaucoup de "skipped" = Elasticsearch est éteint)
```
La plupart utilisent un **vrai** Elasticsearch, avec un index à part (`recettes_test_api`) : tes
recettes ne risquent rien. Redis est remplacé par un faux.

## Questions possibles à l'oral
- **« C'est quoi une API ? »** Un guichet : elle reçoit des demandes à des adresses précises et répond
  en JSON. L'interface n'a pas besoin de savoir qu'Elasticsearch existe.
- **« Pourquoi l'interface ne parle-t-elle pas directement à Elasticsearch ? »** Sécurité (il permet
  aussi de tout effacer), simplicité, et l'API ajoute le cache et vérifie les demandes.
- **« À quoi sert le cache ? »** À ne pas recalculer une réponse déjà donnée. Redis garde tout en
  mémoire, donc il répond plus vite, et Elasticsearch travaille moins.
- **« Pourquoi trier les paramètres dans la clé ? »** Pour que la même recherche écrite dans un autre
  ordre retrouve la même réponse.
- **« Et si une recette change pendant ces 10 minutes ? »** On montre l'ancienne version au pire
  10 minutes. Pour des recettes, c'est sans conséquence.
- **« Comment sont calculés les compteurs ? »** Par des agrégations Elasticsearch. Chaque compteur
  ignore son propre filtre, grâce à `post_filter`.
- **« Différence entre 404, 422 et 503 ? »** 404 : cette recette n'existe pas. 422 : la demande est
  mal écrite. 503 : un service est en panne, il faut réessayer.
- **« Que se passe-t-il si Redis tombe ? »** La recherche continue sans cache.
- **« C'est quoi CORS ? »** Une protection du navigateur : une page web ne peut appeler une autre
  adresse que si celle-ci l'autorise. Notre API l'autorise, pour l'interface de l'étape 6.
