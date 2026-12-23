# Étape 2a : le scraper Marmiton (Scrapy)

## Le principe
Le scraper fait la même chose qu'un humain sur Marmiton, mais automatiquement :

1. Il ouvre une **page de résultats** de recherche (ex. « courgette », page 1). Elle contient **15 recettes**.
2. Il ouvre **chaque recette** et en extrait les informations.
3. Il passe à la **page suivante** (`page=2`, `page=3`…) jusqu'à `MAX_PAGES` (7 par défaut).
4. Il recommence avec le **mot-clé suivant** (poulet, saumon, tarte…).

15 mots-clés × 7 pages × 15 recettes ≈ **1 500 recettes** (un peu moins après les doublons).

## Les fichiers

```
scraper/
├── scrapy.cfg                  dit à Scrapy où sont les réglages
├── requirements.txt            les bibliothèques Python à installer
├── marmiton/
│   ├── settings.py             les réglages "politesse" (délais, réessais…)
│   ├── middlewares.py          change le User-Agent à chaque requête
│   └── spiders/recettes.py     LE scraper (le "spider")
└── tests/
    ├── pages/                  2 vraies pages Marmiton enregistrées
    └── test_spider.py          vérifie le spider sur ces pages, sans internet
```

## Comment le spider lit une recette : le JSON-LD
Chaque page recette contient un bloc caché `<script type="application/ld+json">`. Ce sont des
**données structurées** que Marmiton fournit à Google (pour afficher les étoiles et le temps
dans les résultats Google). On y trouve directement le titre, les ingrédients, les étapes,
les temps, la note…

**Pourquoi le JSON-LD plutôt que les classes CSS de la page ?** C'est plus fiable : Marmiton
change souvent le design de son site (donc les classes CSS), mais il garde ce bloc pour rester
bien référencé sur Google. Seules la **difficulté** et le **coût** n'y sont pas : on les lit
dans la page avec un sélecteur CSS.

## Être poli avec le site (`settings.py`)
| Réglage | Valeur | Pourquoi |
| --- | --- | --- |
| `ROBOTSTXT_OBEY` | `True` | On respecte les règles que Marmiton donne aux robots (`/robots.txt`) |
| `DOWNLOAD_DELAY` | 1 s (aléatoire 0,5 à 1,5 s) | Ne pas surcharger le site, ne pas ressembler à une attaque |
| `CONCURRENT_REQUESTS_PER_DOMAIN` | 2 | Au maximum 2 pages en même temps |
| `AUTOTHROTTLE_ENABLED` | `True` | Si le site ralentit, Scrapy ralentit aussi |
| `RETRY_HTTP_CODES` | 429, 5xx | 429 = « trop de requêtes » : on attend et on réessaie (3 fois max) |
| User-Agent aléatoire | 4 navigateurs | Ne pas envoyer 1 500 fois la même identité « robot » |

## Gestion des erreurs
- **404** (page introuvable) : on ne plante pas, on compte l'erreur (`erreurs/404`) et on continue.
- **429 / 5xx** : réessai automatique.
- **Changement du site** : si une page recette n'a plus de JSON-LD, ou si une page de
  résultats n'a plus aucune recette, on **n'insère pas de recette vide** : on écrit une
  erreur dans les logs et on compte une alerte (`alertes/...`). À la fin du scraping, Scrapy
  affiche toutes ces statistiques.
- **Le pied de page** contient 5 liens de recettes populaires sans rapport avec la recherche :
  le sélecteur `.search-list__item a` ne prend que les liens de la zone des résultats.

## Données brutes
Le spider renvoie les données **telles quelles** (`"PT50M"`, `"4 personnes"`, `"250 g de boeuf
haché"`…). Le nettoyage, c'est l'étape 3. On garde ainsi une trace exacte de ce que le site a envoyé.

## À faire sur ton ordinateur

```bash
cd marmiton-search/scraper
python3 -m venv .venv               # crée un environnement Python isolé pour le projet
source .venv/bin/activate           # l'active (le terminal affiche (.venv))
pip install -r requirements.txt     # installe Scrapy et pytest

python -m pytest -q                 # 1) les tests : doit afficher "6 passed"

# 2) un petit scraping de test : 1 mot-clé, 2 pages = 30 recettes, ~1 minute
scrapy crawl recettes -a mots_cles=courgette -a max_pages=2 -O test.json
```
Ouvre ensuite `test.json` : tu dois voir une liste de 30 recettes. À la fin du terminal,
Scrapy affiche ses statistiques (`recettes/extraites`, `erreurs/404`, `alertes/...`).

> La prochaine fois, il suffira de `cd marmiton-search/scraper` puis
> `source .venv/bin/activate`.

## Questions possibles à l'oral
- **« Comment ton scraper gère la pagination ? »** On construit l'URL de la page suivante
  (`page=N+1`) jusqu'à `MAX_PAGES`, ou jusqu'à une page sans résultats.
- **« Que se passe-t-il si Marmiton renvoie une erreur 429 ? »** Scrapy réessaie jusqu'à
  3 fois, et AutoThrottle ralentit le rythme.
- **« Le site change le nom d'une classe CSS demain : comment vous en rendez-vous compte ? »**
  Les pages de résultats sans recette et les fiches sans JSON-LD sont comptées comme alertes
  et écrites en ERROR dans les logs. Un test automatique (`test_changement_du_site_detecte`)
  simule justement ce cas.
- **« Pourquoi le JSON-LD ? »** Données structurées, plus stables que le HTML visible.
- **« Pourquoi des données brutes et pas déjà nettoyées ? »** Pour garder une trace exacte de
  la source, et pouvoir refaire le nettoyage si on change les règles, sans re-scraper.
