# Contrats : le format des données partagé entre nous deux

Ce fichier dit **exactement** à quoi ressemble une recette nettoyée. C'est le « contrat » entre
la partie de Lilou (scraper → nettoyage → Mongo) et celle de Camille (Mongo → Elasticsearch → API).
Si on change un champ, on met ce fichier à jour **et on prévient l'autre**.

## Une recette nettoyée (collection Mongo `recettes`)

| Champ | Type | Exemple | Remarque |
| --- | --- | --- | --- |
| `id` | texte | `"22983"` | identifiant Marmiton, **unique** (clé de déduplication) |
| `url` | texte | `"https://www.marmiton.org/recettes/recette_..._22983.aspx"` | |
| `titre` | texte | `"Gratin de Courgettes à la viande"` | sans « : la meilleure recette » |
| `categorie` | texte ou null | `"Plat principal"` | moment du repas : Entrée, Plat principal, Dessert, Accompagnement… |
| `type_plat` | texte ou null | `"gratin de légumes"` | famille de recette (tiré des mots-clés Marmiton) |
| `temps_preparation` | entier ou null | `60` | en **minutes** |
| `temps_cuisson` | entier ou null | `60` | en minutes |
| `temps_total` | entier ou null | `120` | en minutes |
| `portions` | entier ou null | `6` | nombre de personnes |
| `ingredients` | liste de textes | `["6 courgettes de taille moyenne", "1 oignon"]` | texte complet, avec quantités |
| `etapes` | liste de textes | `["Couper la moitié de l'oignon…"]` | dans l'ordre |
| `tags` | liste de textes | `["courgette", "oignon", "viande hachée"]` | ingrédients en version courte |
| `note` | décimal ou null | `4.8` | sur 5 |
| `nb_avis` | entier ou null | `258` | |
| `difficulte` | texte ou null | `"Facile"` | une de : Très facile, Facile, Moyenne, Difficile |
| `cout` | texte ou null | `"Moyen"` | une de : Bon marché, Moyen, Assez cher |
| `auteur` | texte ou null | `"Anonyme"` | |
| `image` | texte (URL) ou null | `"https://assets.afcdn.com/..."` | |
| `date_publication` | texte ISO ou null | `"2006-10-23T11:43:00+02:00"` | ⚠️ **peu fiable** : beaucoup de recettes ont la date de migration du site (2006-10-23) |
| `date_scraping` | texte ISO | `"2026-12-28T12:00:00+00:00"` | quand on a récupéré la recette (UTC) |

## L'index Elasticsearch `recettes` (étape 4)
Mêmes champs, mêmes noms que ci-dessus. Le détail est dans `indexation/indexeur/mapping.py`.
- **Recherche plein texte** (analyseur français) : `titre`, `ingredients`, `etapes`, `tags`, `type_plat.texte`.
- **Filtres exacts** (type `keyword`) : `categorie`, `type_plat`, `difficulte`, `cout`, `auteur`.
- **Filtres par intervalle / tri** : `temps_preparation`, `temps_cuisson`, `temps_total`, `portions`,
  `note`, `nb_avis`, et les deux dates.
- **Affichage seulement** (pas cherchables) : `url`, `image`.
- `id` est l'identifiant du document : réindexer une recette la **remplace** au lieu de la dupliquer.

⚠️ `type_plat` a deux noms : `type_plat` pour **filtrer**, `type_plat.texte` pour **chercher** des mots.

⚠️ L'indexeur repère les nouvelles recettes grâce à `date_scraping` : garder ce champ toujours rempli,
en UTC et au même format. Si on ajoute un champ au contrat, l'ajouter aussi dans `mapping.py`.

## L'API (étape 5) : ce que l'interface demande et reçoit

> **Proposition à valider ensemble (Lilou + Camille).** Elle vient de la maquette de l'interface :
> barre de recherche, filtres à gauche avec compteurs, tri, cartes de résultats, fiche d'une recette.
>
> Codée telle quelle dans `api/` (étape 5), avec les [précisions](#précisions-ajoutées-en-codant-lapi) plus bas.

Le 2e contrat, entre la partie de Camille (API) et celle de Lilou (interface) :
```
Lilou (scraper) ──[recette dans Mongo, ci-dessus]──> Camille (ES + API)
Camille (API)   ──[réponses de l'API, ci-dessous]──> Lilou (interface)
```

Trois adresses : `/recherche`, `/recettes/{id}` et, depuis l'étape 7, `/recettes/{id}/similaires`.

### 1. `GET /recherche` : la page de résultats

Tous les paramètres sont **facultatifs**.

| Paramètre | Exemple | Effet |
| --- | --- | --- |
| `q` | `courgette chèvre` | texte libre (titre, ingrédients, tags, type de plat…). Vide = toutes les recettes |
| `categorie` | `Plat principal` | filtre ; **répétable** |
| `type_plat` | `soupe` | filtre ; **répétable** |
| `difficulte` | `Facile` | filtre ; **répétable** |
| `cout` | `Bon marché` | filtre ; **répétable** |
| `note_min` | `4.5` | garde les recettes avec `note >= 4.5` |
| `temps_max` | `30` | garde les recettes avec `temps_total <= 30` (minutes) |
| `tri` | `note_desc` | voir la liste ci-dessous. Par défaut : `pertinence` |
| `page` | `2` | numéro de page, à partir de 1. Par défaut : 1 |
| `taille` | `20` | nombre de recettes par page. Par défaut : 20 |

Règle de combinaison :
- **plusieurs valeurs d'un même filtre = OU** : `type_plat=soupe&type_plat=lasagnes` → soupes **ou** lasagnes ;
- **des filtres différents = ET** : `difficulte=Facile&temps_max=30` → faciles **et** en 30 min max.

Valeurs de `tri` :

| `tri` | Ordre |
| --- | --- |
| `pertinence` | les plus proches du texte cherché d'abord (score Elasticsearch) |
| `note_desc` | de la meilleure note à la moins bonne |
| `note_asc` | de la moins bonne note à la meilleure |
| `date_desc` | plus récentes d'abord. ⚠️ 64 % des recettes ont la fausse date du 23/10/2006 : on ne propose pas « plus anciennes » |
| `temps_asc` | plus rapides d'abord |
| `temps_desc` | plus longues d'abord |
| `avis_desc` | plus d'avis d'abord |

Exemple : `GET /recherche?q=courgette&difficulte=Facile&temps_max=60&tri=note_desc`

Réponse :
```json
{
  "total": 132,
  "page": 1,
  "taille": 20,
  "resultats": [
    {
      "id": "22983",
      "titre": "Gratin de Courgettes à la viande",
      "image": "https://assets.afcdn.com/...",
      "categorie": "Plat principal",
      "type_plat": "gratin de légumes",
      "note": 4.8,
      "nb_avis": 258,
      "temps_total": 120,
      "difficulte": "Facile"
    }
  ],
  "filtres": {
    "categorie":  { "Plat principal": 80, "Entrée": 41, "Dessert": 11 },
    "type_plat":  { "gratin de légumes": 25, "soupe": 18, "tarte salée": 12 },
    "difficulte": { "Très facile": 70, "Facile": 50, "Moyenne": 12 },
    "cout":       { "Bon marché": 90, "Moyen": 40, "Assez cher": 2 }
  },
  "depuis_cache": false,
  "approximatif": false
}
```

- `resultats` : la **version courte** d'une recette, juste ce qu'il faut pour une carte.
- `filtres` : les **compteurs** affichés à côté de chaque case (agrégations Elasticsearch).
  - Seulement les valeurs **présentes** (pas de valeur à 0), triées de la plus fréquente à la moins fréquente.
  - Le compteur d'un filtre tient compte de **tous les autres filtres, mais pas de lui-même**.
    Ainsi, en cochant « Facile », les autres difficultés restent visibles avec leur nombre, et on
    peut en cocher une 2e.
- `depuis_cache` : `true` si la réponse vient du cache Redis. Pratique pour la démo et l'oral.
- `approximatif` (étape 7) : `true` si un mot tapé n'existe dans aucune recette et qu'on a donc cherché
  des mots proches (« corgette » → recettes à la courgette). Voir [07-recherche-avancee.md](07-recherche-avancee.md).

### 2. `GET /recettes/{id}` : la fiche d'une recette

Exemple : `GET /recettes/22983`

Réponse : la recette **complète**, avec les mêmes champs que la recette nettoyée (tableau du haut),
sauf `date_scraping`. Si l'id n'existe pas : erreur **404**.

```json
{
  "id": "22983",
  "url": "https://www.marmiton.org/recettes/recette_..._22983.aspx",
  "titre": "Gratin de Courgettes à la viande",
  "categorie": "Plat principal",
  "type_plat": "gratin de légumes",
  "temps_preparation": 60, "temps_cuisson": 60, "temps_total": 120,
  "portions": 6,
  "ingredients": ["6 courgettes de taille moyenne", "1 oignon"],
  "etapes": ["Couper la moitié de l'oignon en lamelles…"],
  "tags": ["courgette", "oignon", "viande hachée"],
  "note": 4.8, "nb_avis": 258,
  "difficulte": "Facile", "cout": "Moyen",
  "auteur": "Anonyme",
  "image": "https://assets.afcdn.com/...",
  "date_publication": "2006-10-23T11:43:00+02:00"
}
```

### 3. `GET /recettes/{id}/similaires` : les recettes qui ressemblent (étape 7)

Exemple : `GET /recettes/22983/similaires?taille=4`

| Paramètre | Effet |
| --- | --- |
| `taille` | nombre maximum de recettes, de 1 à 20. Par défaut : 4 |

Réponse : la plus proche d'abord. Chaque recette a **exactement les mêmes champs qu'une carte** de
`/recherche`, donc l'interface peut réutiliser `fabriquerCarte`.
```json
{ "resultats": [ { "id": "21369", "titre": "Velouté de courgettes", "...": "..." } ] }
```
- La recette elle-même n'est jamais dans la liste.
- La liste peut être plus courte que `taille`, ou **vide** : dans ce cas, ne pas afficher le bloc.
- Id inconnu : erreur **404**, comme pour la fiche.

**À savoir pour l'affichage** (partie de Lilou) :
- cliquer sur une recette similaire ouvre une fiche **depuis une fiche** : « ← Retour aux résultats »
  utilise `history.back()`, il reviendra donc à la fiche précédente et pas à la liste ;
- quand `approximatif` vaut `true`, un petit message serait utile, par exemple :
  « Aucune recette avec « corgette ». Voici les plus proches. »

### Ce que l'interface affiche avec ces champs
- **Carte** : image, catégorie, titre ; ligne 1 = note (+ nb d'avis) et temps ; ligne 2 = difficulté.
- **Fiche** : temps, portions, note, difficulté, coût, date ; ingrédients ; étapes ; tags ;
  « Recette proposée par {auteur} » en bas ; lien vers Marmiton.
- **Filtres (à gauche)** : catégorie, difficulté, coût (cases à cocher + compteurs), type de plat
  (liste déroulante + pastilles avec ×), note minimum (Toutes / 4,5+ / 4,7+ / 4,8+), temps
  (Tous / ≤ 20 min / ≤ 30 min / ≤ 1 h).

### Le cache Redis (étape 5)
La clé du cache = l'adresse complète de la recherche, paramètres **triés** (pour que
`?a=1&b=2` et `?b=2&a=1` tombent sur la même clé). Durée de vie proposée : 10 minutes.

### Précisions ajoutées en codant l'API
Ce que la proposition ne disait pas. **À valider ensemble aussi.**
- **`q`** : **tous** les mots doivent être présents, dans le titre, le type de plat, les tags ou les
  ingrédients. On ne cherche pas dans les étapes. 200 caractères maximum.
- **`taille`** : 100 maximum. On ne peut pas aller au-delà de la 10 000e recette (`page` × `taille`).
- **Tri** : à égalité, plus d'avis d'abord. Les recettes sans note ou sans temps sont à la fin.
- **Champ inconnu** : il est présent et vaut `null` (jamais absent).
- **Filtre coché sans résultat** : sa valeur n'est pas dans `filtres` (pas de valeur à 0). L'interface
  doit donc garder elle-même la case cochée à l'écran.
- **Cache** : une recherche sans résultat n'est pas gardée.
- **Erreurs** : `404` recette inconnue, `422` paramètre incorrect, `503` Elasticsearch éteint ou index
  pas encore créé. Le champ `detail` explique le problème (un texte ; pour `422`, souvent une liste).
- **Adresse** : http://localhost:8000. Appels autorisés depuis n'importe quelle page web (CORS).
