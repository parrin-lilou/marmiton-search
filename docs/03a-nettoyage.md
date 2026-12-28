# Étape 3a : nettoyer les recettes

## Pourquoi nettoyer ?
Le spider renvoie les données **brutes**, telles que Marmiton les donne. Pour un moteur de recherche,
il faut des données **utilisables** : on ne peut pas filtrer « moins de 30 min » sur le texte
`"PT1H25M"`, ni « pour 4 personnes » sur `"4 personnes"`. Il faut des **nombres** et des textes propres.

On garde **les deux versions** : la brute (trace exacte de la source, on peut refaire le nettoyage
sans re-scraper) et la propre (pour la recherche). Elles iront dans Mongo à l'étape 3b.

## Ce qu'on nettoie
| Champ | Brut | Nettoyé |
| --- | --- | --- |
| titre | `"Tarte aux pommes : la meilleure recette"` | `"Tarte aux pommes"` |
| temps (×3) | `"PT1H25M"` (format ISO 8601) | `85` minutes |
| portions | `"4 personnes"` | `4` |
| étapes, ingrédients | `" Préchauffer…\r\n "`, `", fermer…"` | textes sans espaces en trop, sans morceaux vides |
| mots_cles | une longue chaîne | `type_plat` + `tags` (voir plus bas) |
| difficulté, coût | CSS | vérifiés parmi les valeurs connues ; **roue de secours** dans les mots-clés si le CSS est vide |
| date_scraping | (absent) | ajouté : quand on a récupéré la recette |

Le format exact de la recette propre est dans **[contrats.md](contrats.md)** (à montrer à Camille).

## Le champ « keywords » de Marmiton
Caché dans le JSON-LD, il suit toujours le même ordre :
```
"Velouté de courgettes, soupe, courgette, Vache qui rit®, bouillon, Très facile, Bon marché"
 └──── titre ───────┘  └type┘  └──────────── tags ───────────┘  └ difficulté, coût ┘
```
**Le piège** : certains titres contiennent des virgules (`"Tarte thon, tomate et moutarde"`).
On enlève donc d'abord le titre, **puis** on coupe aux virgules. Si le texte ne commence pas par le
titre (format changé), on met `type_plat = null` plutôt que de deviner.

**Limite connue** : quand Marmiton n'a pas de type de plat pour une recette, le 2e mot-clé est
un ingrédient (ex. les Timbales de Jeanne → `type_plat = "saumon fumé"`). On ne peut pas le
détecter automatiquement ; c'est rare (1 recette sur 29 dans notre test).

**La roue de secours** : si le sélecteur CSS de la difficulté ou du coût est cassé (valeur `null`),
on cherche l'une des valeurs connues (`Très facile`, `Facile`, `Moyenne`, `Difficile` /
`Bon marché`, `Moyen`, `Assez cher`) dans les mots-clés. On cherche une **valeur**, pas une position,
car certains mots-clés finissent par un mot en plus (`"..., Très facile, Bon marché, rapide"`).

## Fichiers
- `scraper/marmiton/nettoyage.py` : une petite fonction par champ, et `nettoyer(recette_brute)`.
- `scraper/tests/donnees/recettes_brutes.json` : 5 vraies recettes brutes de notre crawl, choisies
  pour leurs pièges (virgules dans le titre, étapes sales, mot après le coût…).
- `scraper/tests/test_nettoyage.py` : les tests.
- `docs/contrats.md` : le format de la recette propre, pour Camille.

## À faire sur ton ordinateur
```bash
cd marmiton-search
git fetch && git checkout etape-3a-nettoyage
cd scraper && source .venv/bin/activate
python -m pytest -q                              # doit afficher "36 passed"
python -m marmiton.nettoyage test1.json          # affiche tes 29 recettes nettoyées
```

## Questions possibles à l'oral
- **« Pourquoi garder les données brutes ? »** Traçabilité, et pouvoir refaire le nettoyage si on
  change une règle, sans re-scraper le site.
- **« Comment convertissez-vous les durées ? »** Marmiton donne le format ISO 8601 (`PT1H25M`) ;
  une expression régulière lit les jours, heures et minutes, et on calcule le total en minutes.
- **« Que se passe-t-il si une valeur est illisible ? »** On met `null` plutôt qu'une valeur fausse.
- **« Comment trouvez-vous le type de plat ? »** Dans le champ `keywords` du JSON-LD, juste après le
  titre ; on retire le titre avant de découper, à cause des titres qui contiennent des virgules.
- **« La date de publication est-elle fiable ? »** Non : beaucoup de recettes ont le 23/10/2006,
  probablement la date de migration du site. On la garde mais on le signale.
