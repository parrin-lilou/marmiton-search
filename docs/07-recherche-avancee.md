# Étape 7 : la recherche avancée (fautes de frappe, recettes similaires)

## Le but
Utiliser deux fonctions avancées d'Elasticsearch :
1. **la tolérance aux fautes** : « corgette » trouve les recettes à la courgette ;
2. **les recettes similaires** : « si tu aimes ce gratin, regarde aussi… ».

Tout se passe dans l'**API** (dossier `api/`). L'index ne change pas : **rien à réindexer**.

## 1. La tolérance aux fautes

### L'idée : compter les lettres à changer
Elasticsearch compte le nombre de changements pour passer d'un mot à l'autre. On appelle ça la
**distance d'édition** (ou distance de Levenshtein). Un changement, c'est :

| Changement | Exemple |
| --- | --- |
| une lettre oubliée | c**o**rgette → c**ou**rgette |
| une lettre en trop | cour**r**gette → courgette |
| une lettre remplacée | co**i**rgette → co**u**rgette |
| deux lettres voisines inversées | cour**eg**tte → cour**ge**tte |

La recherche qui accepte ces changements s'appelle une recherche **floue** (*fuzzy*).

### Combien de fautes accepte-t-on ?
Cela dépend de la longueur du mot. C'est le réglage `FAUTES_ACCEPTEES = "AUTO:4,8"` :

| Longueur du mot | Fautes acceptées | Pourquoi |
| --- | --- | --- |
| 1 à 3 lettres | 0 | sinon « sol » trouverait « sel » |
| 4 à 7 lettres | 1 | |
| 8 lettres et plus | 2 | un long mot reste reconnaissable |

La longueur est celle du mot **après** l'analyseur français de l'étape 4 : « corgette » devient
`corget`, 6 lettres. `courget` est à 1 changement : trouvé.

### On ne corrige que les mots inconnus
Accepter des fautes partout serait une mauvaise idée : « poire » trouverait aussi « poivre », alors
que « poire » est bien écrit. L'API procède donc par étapes :
```
« gratin corgette »
  1. recherche normale ─────────────> des résultats ? on les renvoie, fini
          │ aucun
  2. chaque mot existe-t-il dans au moins une recette ?
          gratin : oui      corgette : non  <- sans doute une faute
          │
  3. nouvelle recherche : « gratin » exact + « corgette » avec fautes acceptées
```
- Une recherche bien écrite donne donc **exactement les mêmes résultats qu'avant**, et ne coûte rien de plus.
- « thon citron » sans résultat reste sans résultat : les deux mots existent, il n'y a rien à corriger.
- La réponse contient `"approximatif": true` quand on a corrigé, pour que l'interface puisse le dire.

**Limites connues**
- Si quelqu'un a fait **la même faute** dans une recette Marmiton, le mot « existe » : on ne corrige pas.
- Un autre mot peut être aussi proche que le bon : « corgette » peut aussi trouver « cornet ».
- Un mot trop abîmé (« oinion » pour « oignon » : 2 changements sur 6 lettres) ne trouve rien.

## 2. Les recettes similaires
Nouvelle adresse : `GET /recettes/22983/similaires`. Elle utilise la requête **`more_like_this`**
(« plus comme ça ») :
1. Elasticsearch prend la recette et repère ses mots **les plus parlants**. Un mot rare (« thon »)
   compte beaucoup ; un mot présent presque partout (« sel ») compte très peu.
2. Il cherche les autres recettes qui contiennent ces mots, la plus proche d'abord.

On compare le **titre**, le **type de plat** et les **tags** (les ingrédients en version courte).
Pas les ingrédients complets : « 2 cuillères à soupe » rapprocherait des recettes sans rapport.

L'affichage en bas de la fiche se fait dans l'interface. Le format est dans [contrats.md](contrats.md).

## Les fichiers modifiés (dossier `api/`)

| Fichier | Ce qui change |
| --- | --- |
| `app/recherche.py` | les nouvelles requêtes Elasticsearch |
| `app/main.py` | la 2e recherche en cas de mot inconnu, et la nouvelle adresse |
| `app/modeles.py` | `approximatif`, et la forme de la réponse « similaires » |
| `tests/test_fautes.py`, `tests/test_similaires.py` | les nouveaux tests |

## À faire sur ton ordinateur
Avec Docker Desktop ouvert :
```bash
cd ~/marmiton-search
docker compose up -d --build api interface
docker compose ps                        # attends "healthy" pour api
```

**Essaye !** Dans ton navigateur :
- http://localhost:8080 : cherche « corgette », puis « gratin corgette » ;
- http://localhost:8000/recherche?q=corgette : `approximatif` (à la fin) vaut `true` ;
- http://localhost:8000/recherche?q=courgette : `approximatif` vaut `false` ;
- http://localhost:8000/docs : `GET /recettes/{id}/similaires`, `Try it out`, avec l'id d'une recette
  (le nombre à la fin de l'adresse quand tu ouvres une fiche).

(Dans `06a-interface.md`, le test « corgette → aucune recette » n'est donc plus vrai. Pour voir ce
message, cherche « hippopotame ».)

Les tests :
```bash
source .venv/bin/activate
cd api
python -m pytest -q                      # "77 passed"
```

## Questions possibles à l'oral
- **« Comment marche la tolérance aux fautes ? »** Elasticsearch compte les lettres à changer pour
  passer d'un mot à l'autre (distance d'édition), et accepte 1 ou 2 changements selon la longueur.
- **« Pourquoi ne pas l'activer tout le temps ? »** Des mots bien écrits se ressemblent (poire et
  poivre) : les résultats seraient moins bons. On corrige seulement les mots absents de toutes les recettes.
- **« Est-ce que ça ralentit la recherche ? »** Pas quand elle trouve quelque chose : une seule
  requête, comme avant. Sinon, 1 ou 2 requêtes de plus, et le résultat corrigé est gardé dans Redis.
- **« Comment savez-vous qu'un mot n'existe pas ? »** Une agrégation compte les recettes qui
  contiennent chaque mot. 0 = mot inconnu.
- **« Comment trouvez-vous les recettes similaires ? »** Avec `more_like_this` : les mots les plus
  parlants d'une recette servent à chercher les autres. Un mot rare compte plus qu'un mot courant.
- **« C'est de l'intelligence artificielle ? »** Non, ce sont des statistiques sur les mots : il ne
  sait pas qu'une courge ressemble à un potiron.
