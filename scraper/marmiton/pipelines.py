"""Pipeline Mongo : chaque recette renvoyée par le spider passe ici, comme sur un tapis roulant.

  1. on enregistre la recette BRUTE dans la collection `recettes_brutes`
  2. on la NETTOIE (marmiton/nettoyage.py)
  3. on enregistre la recette PROPRE dans la collection `recettes`
  4. on note son id dans Redis ("déjà vue") : seulement quand elle est bien dans Mongo

Pas de doublons : index unique sur `id` + "upsert" (mise à jour si elle existe, sinon ajout).

À la toute fin du crawl, un RAPPORT est ajouté dans la collection `rapports_scraping`.
"""
import warnings
from datetime import datetime, timezone

# Avertissement sans conséquence de la bibliothèque cryptography, importée par pymongo
warnings.filterwarnings("ignore", message="DSA is deprecated")

import pymongo  # noqa: E402
from scrapy import signals  # noqa: E402

from marmiton.nettoyage import nettoyer  # noqa: E402
from marmiton.spiders.recettes import CLE_VUES  # noqa: E402

COLLECTION_BRUTES = "recettes_brutes"
COLLECTION_PROPRES = "recettes"
COLLECTION_RAPPORTS = "rapports_scraping"


class MongoPipeline:
    def __init__(self, crawler, mongo_url, mongo_base):
        self.crawler = crawler          # le moteur Scrapy : donne accès au spider et aux stats
        self.mongo_url = mongo_url
        self.mongo_base = mongo_base
        self.client = None
        self.base = None

    @classmethod
    def from_crawler(cls, crawler):
        # Scrapy crée le pipeline avec les réglages de settings.py
        pipeline = cls(
            crawler,
            mongo_url=crawler.settings.get("MONGO_URL", "mongodb://localhost:27017"),
            mongo_base=crawler.settings.get("MONGO_BASE", "marmiton"),
        )
        # Le rapport est écrit au signal "spider_closed" : c'est le tout dernier moment du crawl,
        # quand toutes les stats (et les alertes de spider.closed) sont connues.
        crawler.signals.connect(pipeline.ecrire_rapport, signal=signals.spider_closed)
        return pipeline

    def connecter(self):
        """Connexion à Mongo (remplacée par un faux Mongo dans les tests)."""
        return pymongo.MongoClient(self.mongo_url, serverSelectionTimeoutMS=5000)

    # ------------------------------------------------ au début du crawl
    def open_spider(self):
        spider = self.crawler.spider
        self.client = self.connecter()
        # Sans Mongo, on ne peut rien enregistrer : on s'arrête tout de suite avec un message clair
        try:
            self.client.admin.command("ping")
        except pymongo.errors.PyMongoError:
            spider.logger.error("Mongo injoignable sur %s : lance d'abord 'docker compose up -d mongo'",
                                self.mongo_url)
            raise
        self.base = self.client[self.mongo_base]

        # Index unique sur "id" : Mongo refuse deux recettes avec le même id
        self.base[COLLECTION_BRUTES].create_index("id", unique=True)
        self.base[COLLECTION_PROPRES].create_index("id", unique=True)

        self.reconstruire_redis(spider)

    def reconstruire_redis(self, spider):
        """Si Redis a perdu sa mémoire mais que Mongo a des recettes, on recopie les id."""
        if spider.redis is None:
            return
        nb_mongo = self.base[COLLECTION_PROPRES].count_documents({})
        if nb_mongo and spider.redis.scard(CLE_VUES) == 0:
            ids = self.base[COLLECTION_PROPRES].distinct("id")
            spider.redis.sadd(CLE_VUES, *ids)
            spider.crawler.stats.set_value("redis/reconstruit_depuis_mongo", len(ids))
            spider.logger.warning("Redis était vide : %d id recopiés depuis Mongo", len(ids))

    # ------------------------------------------------ pour chaque recette
    def process_item(self, item):
        spider = self.crawler.spider
        brute = dict(item)
        propre = nettoyer(brute)

        # upsert : remplace la recette si cet id existe déjà, sinon l'ajoute
        self.base[COLLECTION_BRUTES].replace_one({"id": brute["id"]}, brute, upsert=True)
        resultat = self.base[COLLECTION_PROPRES].replace_one({"id": propre["id"]}, propre, upsert=True)

        if resultat.upserted_id is not None:
            spider.crawler.stats.inc_value("mongo/recettes_ajoutees")
        else:
            spider.crawler.stats.inc_value("mongo/recettes_mises_a_jour")

        # Seulement maintenant qu'elle est bien dans Mongo : on la note "vue" dans Redis
        spider.marquer_vue(brute["id"])
        return item

    # ------------------------------------------------ à la fin du crawl
    def close_spider(self):
        spider = self.crawler.spider
        if self.base is not None:
            total = self.base[COLLECTION_PROPRES].count_documents({})
            spider.crawler.stats.set_value("mongo/total_recettes", total)
            spider.logger.info("Mongo : %d recettes au total dans la collection '%s'",
                               total, COLLECTION_PROPRES)

    # ------------------------------------------------ le rapport du crawl
    def ecrire_rapport(self, spider, reason):
        """Résume le crawl dans un document de la collection `rapports_scraping`."""
        if self.base is None:            # Mongo n'a jamais répondu : rien à écrire
            return
        rapport = construire_rapport(self.crawler.stats.get_stats(), reason, spider.mots_cles)
        self.base[COLLECTION_RAPPORTS].insert_one(dict(rapport))   # copie : Mongo ajoute un _id
        spider.logger.info("Rapport de scraping : %s (%d ajoutées, %d erreurs, alertes : %s)",
                           rapport["statut"], rapport["recettes_ajoutees"], rapport["erreurs"],
                           rapport["alertes"] or "aucune")
        self.client.close()


def construire_rapport(stats, raison, mots_cles):
    """Transforme les stats Scrapy en un petit rapport lisible, avec un statut OK / PROBLÈME."""
    debut = stats.get("start_time")
    fin = stats.get("finish_time") or datetime.now(timezone.utc)
    alertes = sorted(cle.removeprefix("alertes/") for cle in stats if cle.startswith("alertes/"))
    erreurs = stats.get("log_count/ERROR", 0)

    probleme = raison != "finished" or erreurs > 0 or bool(alertes)
    return {
        "debut": debut,
        "fin": fin,
        "duree_secondes": round((fin - debut).total_seconds(), 1) if debut else None,
        "nb_mots_cles": len(mots_cles),
        "pages_telechargees": stats.get("downloader/response_count", 0),
        "recettes_extraites": stats.get("recettes/extraites", 0),
        "recettes_ajoutees": stats.get("mongo/recettes_ajoutees", 0),
        "recettes_mises_a_jour": stats.get("mongo/recettes_mises_a_jour", 0),
        "recettes_deja_vues": stats.get("recettes/deja_vues", 0),
        "total_recettes": stats.get("mongo/total_recettes", 0),
        "erreurs": erreurs,
        "alertes": alertes,
        "raison_fin": raison,
        "statut": "PROBLÈME" if probleme else "OK",
    }
