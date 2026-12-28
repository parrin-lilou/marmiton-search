"""Spider Marmiton : récupère des recettes à partir de recherches par mot-clé.

Parcours, comme un humain sur le site :
  1. page de résultats "courgette"  -> 15 liens de recettes
  2. chaque lien -> fiche recette -> on extrait les infos
  3. on recommence avec le mot-clé suivant

Pourquoi seulement la PREMIÈRE page de résultats ?
  Le robots.txt de Marmiton interdit la pagination des recherches :
      Disallow: /recettes/recherche.aspx?aqt=*page*
  On respecte cette règle (ROBOTSTXT_OBEY = True). Pour avoir beaucoup de recettes,
  on utilise donc beaucoup de mots-clés (~100 x 15 = ~1 500 recettes).

Mémoire entre deux lancements (Redis) :
  Les id des recettes déjà récupérées sont notés dans un SET Redis "recettes:vues".
  Au lancement suivant, on saute ces recettes : on ne télécharge que les NOUVELLES.

Lancer (depuis le dossier scraper/, avec Redis démarré : docker compose up -d redis) :
  scrapy crawl recettes -O recettes.json                       # tous les mots-clés
  scrapy crawl recettes -a mots_cles=courgette,tarte -O test.json
"""
import json
import os
import re

import redis
import scrapy

# ~100 mots-clés variés pour couvrir toute la cuisine. Chaque mot-clé donne 15 recettes.
MOTS_CLES = [
    # viandes et poissons
    "poulet", "boeuf", "porc", "veau", "agneau", "canard", "dinde", "lapin", "jambon",
    "lardons", "saucisse", "chorizo", "saumon", "thon", "cabillaud", "crevettes",
    "moules", "sardine", "colin", "truite",
    # légumes
    "courgette", "aubergine", "tomate", "carotte", "poireau", "epinards", "brocoli",
    "chou-fleur", "potiron", "butternut", "champignon", "poivron", "haricots verts",
    "petits pois", "pomme de terre", "patate douce", "oignon", "avocat", "concombre",
    "endive", "asperge", "artichaut", "betterave", "radis",
    # féculents et légumineuses
    "pates", "riz", "lentilles", "pois chiches", "quinoa", "semoule", "boulgour",
    # œufs et fromages
    "oeuf", "fromage", "chevre", "comte", "mozzarella", "feta", "ricotta",
    # fruits
    "pomme", "poire", "banane", "fraise", "framboise", "citron", "orange", "abricot",
    "peche", "cerise", "myrtille", "ananas", "mangue", "noix de coco", "rhubarbe",
    # types de plats
    "soupe", "veloute", "salade", "gratin", "quiche", "tarte", "pizza", "burger",
    "curry", "risotto", "lasagnes", "omelette", "crepes", "gaufres", "cake",
    "gateau", "muffins", "cookies", "brownie", "mousse", "flan", "clafoutis",
    "crumble", "tiramisu", "smoothie", "sauce", "pain", "chocolat", "caramel",
    # régimes et occasions
    "vegetarien", "vegan", "sans gluten", "apero", "barbecue", "noel",
]

URL_RECHERCHE = "https://www.marmiton.org/recettes/recherche.aspx?aqt={mot}"

# Nom du SET Redis qui contient les id des recettes déjà récupérées
CLE_VUES = "recettes:vues"
# Champs lus en CSS (fragiles) : on surveille s'ils sont souvent vides
CHAMPS_SURVEILLES = ["difficulte", "cout"]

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

    def __init__(self, mots_cles=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # -a mots_cles="poulet,tarte" permet de choisir les mots-clés en ligne de commande.
        # Dans Docker, on passe par la variable d'environnement MOTS_CLES. Sinon : les 108.
        mots_cles = mots_cles or os.environ.get("MOTS_CLES")
        self.mots_cles = [m.strip() for m in mots_cles.split(",") if m.strip()] if mots_cles else MOTS_CLES

    @classmethod
    def from_crawler(cls, crawler, *args, **kwargs):
        spider = super().from_crawler(crawler, *args, **kwargs)
        # Connexion à Redis (l'adresse est dans settings.py). La connexion réelle
        # ne se fait qu'à la première commande.
        spider.redis = redis.Redis.from_url(
            crawler.settings.get("REDIS_URL", "redis://localhost:6379/0"), decode_responses=True)
        return spider

    # ------------------------------------------------- mémoire Redis : déjà vue ?
    def deja_vue(self, id_recette):
        """Demande à Redis si cette recette a déjà été récupérée (SISMEMBER)."""
        if self.redis is None:
            return False
        return bool(self.redis.sismember(CLE_VUES, id_recette))

    def marquer_vue(self, id_recette):
        """Note la recette dans Redis (SADD) pour ne plus la télécharger."""
        if self.redis is not None:
            self.redis.sadd(CLE_VUES, id_recette)

    # ------------------------------------------------------------ 1. point de départ
    async def start(self):
        # On vérifie que Redis répond. S'il est éteint, on continue quand même,
        # mais SANS mémoire : toutes les recettes seront re-téléchargées.
        try:
            self.redis.ping()
            self.logger.info("Redis OK : %d recettes déjà vues", self.redis.scard(CLE_VUES))
        except redis.RedisError as erreur:
            self.crawler.stats.inc_value("alertes/redis_indisponible")
            self.logger.error("Redis indisponible (%s) : on scrape sans mémoire", erreur)
            self.redis = None

        for mot in self.mots_cles:
            url = URL_RECHERCHE.format(mot=mot.strip())
            yield scrapy.Request(url, callback=self.parse_resultats)

    # ------------------------------------------------------ 2. une page de résultats
    def parse_resultats(self, response):
        if response.status == 404:
            self.crawler.stats.inc_value("erreurs/404")
            self.logger.warning("Page de résultats introuvable (404) : %s", response.url)
            return

        liens = response.css(SELECTEURS["liens_recettes"]).getall()
        if not liens:
            # Aucune recette : soit le mot-clé ne donne rien, soit Marmiton a changé son HTML.
            # On le signale pour le voir dans le rapport final.
            self.crawler.stats.inc_value("alertes/page_resultats_vide")
            self.logger.error("Aucune recette trouvée sur %s : le sélecteur %r ne marche plus ?",
                              response.url, SELECTEURS["liens_recettes"])
            return

        for lien in dict.fromkeys(liens):  # dict.fromkeys = enlève les doublons en gardant l'ordre
            if self.deja_vue(extraire_id(lien)):
                # Déjà récupérée lors d'un lancement précédent : on ne la retélécharge pas
                self.crawler.stats.inc_value("recettes/deja_vues")
                continue
            yield response.follow(lien, callback=self.parse_recette)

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
        item = {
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

        # On compte les champs CSS vides (vérifiés à la fin dans closed())
        for champ in CHAMPS_SURVEILLES:
            if item[champ] is None:
                self.crawler.stats.inc_value(f"champs_manquants/{champ}")

        # La recette sera notée "vue" dans Redis par le pipeline (pipelines.py),
        # une fois bien enregistrée dans Mongo. Une recette en erreur (404, pas de
        # JSON-LD) n'arrive jamais jusque-là : elle sera retentée la prochaine fois.
        yield item

    # ------------------------------------------------------- 4. à la fin du crawl
    def closed(self, reason):
        """Appelée par Scrapy à la fin : alerte si un champ CSS est souvent vide."""
        stats = self.crawler.stats
        extraites = stats.get_value("recettes/extraites", 0)
        seuil = self.crawler.settings.getfloat("SEUIL_ALERTE_CHAMP_MANQUANT", 0.5)
        for champ in CHAMPS_SURVEILLES:
            manquants = stats.get_value(f"champs_manquants/{champ}", 0)
            if extraites and manquants / extraites > seuil:
                stats.inc_value(f"alertes/champ_souvent_vide/{champ}")
                self.logger.error("%s vide pour %d recettes sur %d : le sélecteur %r ne marche plus ?",
                                  champ, manquants, extraites, SELECTEURS[champ])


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
