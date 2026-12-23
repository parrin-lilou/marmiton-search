"""Spider Marmiton : récupère des recettes à partir de recherches par mot-clé.

Parcours, comme un humain sur le site :
  1. page de résultats "courgette", page 1  -> 15 liens de recettes
  2. chaque lien -> fiche recette -> on extrait les infos
  3. page de résultats suivante (page 2, 3...) jusqu'à MAX_PAGES
  4. on recommence avec le mot-clé suivant

Lancer (depuis le dossier scraper/) :
  scrapy crawl recettes -O recettes.json                       # tous les mots-clés
  scrapy crawl recettes -a mots_cles=courgette -a max_pages=2 -O test.json
"""
import json
import re

import scrapy

# Mots-clés variés pour couvrir toute la cuisine (ingrédients, types de plats, régimes)
MOTS_CLES = [
    "poulet", "boeuf", "saumon", "courgette", "pomme de terre", "chocolat", "pomme",
    "pates", "riz", "soupe", "salade", "gratin", "tarte", "gateau", "vegetarien",
]
MAX_PAGES = 7  # 7 pages x 15 recettes = ~100 recettes par mot-clé

URL_RECHERCHE = "https://www.marmiton.org/recettes/recherche.aspx?aqt={mot}&page={page}"

# Sélecteurs CSS regroupés ici : si Marmiton change son HTML, c'est le seul endroit à modifier.
SELECTEURS = {
    # liens vers les recettes, UNIQUEMENT dans la zone des résultats (pas le pied de page)
    "liens_recettes": ".search-list__item a[href*='/recettes/recette_']::attr(href)",
    # bloc de données structurées JSON-LD
    "json_ld": "script[type='application/ld+json']::text",
    # difficulté et coût : absents du JSON-LD, on les lit dans la page
    "difficulte": ".recipe-primary-properties__item--difficulty ::text",
    "cout": ".recipe-primary-properties__item--cost ::text",
}


class RecettesSpider(scrapy.Spider):
    name = "recettes"
    allowed_domains = ["www.marmiton.org"]
    # Par défaut Scrapy ignore les pages 404 ; on veut les voir pour les compter.
    handle_httpstatus_list = [404]

    def __init__(self, mots_cles=None, max_pages=MAX_PAGES, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # -a mots_cles="poulet,tarte" permet de choisir les mots-clés en ligne de commande
        self.mots_cles = mots_cles.split(",") if mots_cles else MOTS_CLES
        self.max_pages = int(max_pages)

    # ------------------------------------------------------------ 1. point de départ
    async def start(self):
        for mot in self.mots_cles:
            url = URL_RECHERCHE.format(mot=mot.strip(), page=1)
            yield scrapy.Request(url, callback=self.parse_resultats,
                                 cb_kwargs={"mot": mot.strip(), "page": 1})

    # ------------------------------------------------------ 2. une page de résultats
    def parse_resultats(self, response, mot, page):
        if response.status == 404:
            self.crawler.stats.inc_value("erreurs/404")
            self.logger.warning("Page de résultats introuvable (404) : %s", response.url)
            return

        liens = response.css(SELECTEURS["liens_recettes"]).getall()
        if not liens:
            # Plus de résultats (fin de la pagination) OU Marmiton a changé son HTML.
            # Sur la page 1, c'est forcément anormal : on le signale fort.
            if page == 1:
                self.crawler.stats.inc_value("alertes/page_resultats_vide")
                self.logger.error("Aucune recette trouvée sur %s : le sélecteur %r ne marche plus ?",
                                  response.url, SELECTEURS["liens_recettes"])
            return

        for lien in dict.fromkeys(liens):  # dict.fromkeys = enlève les doublons en gardant l'ordre
            yield response.follow(lien, callback=self.parse_recette)

        # Pagination : on construit nous-mêmes l'adresse de la page suivante
        if page < self.max_pages:
            url = URL_RECHERCHE.format(mot=mot, page=page + 1)
            yield scrapy.Request(url, callback=self.parse_resultats,
                                 cb_kwargs={"mot": mot, "page": page + 1})

    # --------------------------------------------------------- 3. une fiche recette
    def parse_recette(self, response):
        if response.status == 404:
            self.crawler.stats.inc_value("erreurs/404")
            self.logger.warning("Recette introuvable (404) : %s", response.url)
            return

        recette = extraire_recette_json_ld(response.css(SELECTEURS["json_ld"]).getall())
        if recette is None:
            # Pas de bloc Recipe : la page a changé de structure. On ne crée pas de
            # recette vide, on compte l'erreur pour la voir dans le rapport final.
            self.crawler.stats.inc_value("alertes/json_ld_absent")
            self.logger.error("Pas de JSON-LD Recipe sur %s", response.url)
            return

        self.crawler.stats.inc_value("recettes/extraites")
        # Données BRUTES : telles que Marmiton les donne. Le nettoyage, c'est l'étape 3.
        yield {
            "id": extraire_id(response.url),
            "url": response.url,
            "titre": recette.get("name"),
            "categorie": recette.get("recipeCategory"),
            "temps_preparation": recette.get("prepTime"),
            "temps_cuisson": recette.get("cookTime"),
            "temps_total": recette.get("totalTime"),
            "portions": recette.get("recipeYield"),
            "ingredients": recette.get("recipeIngredient"),
            "etapes": [e.get("text") for e in recette.get("recipeInstructions", [])
                       if isinstance(e, dict)],
            "note": (recette.get("aggregateRating") or {}).get("ratingValue"),
            "nb_avis": (recette.get("aggregateRating") or {}).get("reviewCount"),
            "auteur": (recette.get("author") or {}).get("name"),
            "date_publication": recette.get("datePublished"),
            "mots_cles": recette.get("keywords"),
            "image": (recette.get("image") or [None])[0],
            "difficulte": texte(response.css(SELECTEURS["difficulte"]).getall()),
            "cout": texte(response.css(SELECTEURS["cout"]).getall()),
        }


# ---------------------------------------------------------------- petites fonctions
def extraire_recette_json_ld(blocs):
    """Renvoie l'objet de type "Recipe" contenu dans le JSON-LD de la page (ou None).

    `blocs` est la liste des textes JSON-LD trouvés dans la page. Sur Marmiton il n'y en a
    qu'un (qui contient plusieurs objets dans "@graph"), mais on boucle par sécurité au cas
    où le site en mettrait plusieurs un jour.
    """
    for bloc in blocs:
        try:
            data = json.loads(bloc)
        except json.JSONDecodeError:
            continue
        # Le JSON-LD peut être un objet seul, une liste, ou un objet avec "@graph"
        objets = data if isinstance(data, list) else data.get("@graph", [data])
        for objet in objets:
            if isinstance(objet, dict) and objet.get("@type") == "Recipe":
                return objet
    return None


def extraire_id(url):
    """'.../recette_courgette-farcie_11173.aspx' -> '11173' (identifiant unique Marmiton)."""
    match = re.search(r"_(\d+)\.aspx", url)
    return match.group(1) if match else None


def texte(morceaux):
    """Assemble des morceaux de texte HTML en une chaîne propre (ou None si vide)."""
    resultat = " ".join(m.strip() for m in morceaux if m.strip())
    return resultat or None
