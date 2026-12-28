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

## Idées pour Elasticsearch (étape 4, Camille)
- **Recherche plein texte** (analyseur français) : `titre`, `ingredients`, `etapes`, `tags`, `type_plat`.
- **Filtres** (type `keyword`) : `categorie`, `type_plat`, `difficulte`, `cout`.
- **Filtres par intervalle / tri** : `temps_total`, `portions`, `note`, `nb_avis`.
- Utiliser `id` comme identifiant du document ES : réindexer une recette la **remplace** au lieu de la dupliquer.

## Réponse de l'API (étape 5)
À définir ensemble au début de l'étape 5.
