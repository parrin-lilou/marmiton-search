"""Tests du pipeline Mongo, avec un FAUX Mongo (mongomock) et un faux Redis : pas besoin de Docker."""
import json
from pathlib import Path

import fakeredis
import mongomock
import pytest
from scrapy.utils.test import get_crawler

from marmiton.pipelines import MongoPipeline, construire_rapport
from marmiton.spiders.recettes import CLE_VUES, RecettesSpider

BRUTES = json.loads((Path(__file__).parent / "donnees" / "recettes_brutes.json").read_text(encoding="utf-8"))


@pytest.fixture
def spider():
    crawler = get_crawler(RecettesSpider)
    crawler.stats.open_spider()
    spider = RecettesSpider.from_crawler(crawler)
    spider.redis = fakeredis.FakeRedis(decode_responses=True)
    crawler.spider = spider             # pendant un vrai crawl, c'est Scrapy qui fait ce lien
    return spider


@pytest.fixture
def faux_mongo():
    return mongomock.MongoClient()


@pytest.fixture
def pipeline(spider, faux_mongo):
    pipeline = MongoPipeline(spider.crawler, "mongodb://faux", "marmiton")
    pipeline.connecter = lambda: faux_mongo        # on branche le faux Mongo
    pipeline.open_spider()
    return pipeline


def test_brute_et_propre_enregistrees(pipeline, spider, faux_mongo):
    pipeline.process_item(dict(BRUTES[0]))
    base = faux_mongo["marmiton"]
    brute = base["recettes_brutes"].find_one({"id": "21369"})
    propre = base["recettes"].find_one({"id": "21369"})
    assert brute["titre"] == "Velouté de courgettes : la meilleure recette"   # telle quelle
    assert propre["titre"] == "Velouté de courgettes"                         # nettoyée
    assert propre["temps_total"] == 25


def test_pas_de_doublon(pipeline, spider, faux_mongo):
    """La même recette 2 fois -> 1 seule dans Mongo (upsert), comptée 1 ajout + 1 mise à jour."""
    pipeline.process_item(dict(BRUTES[0]))
    pipeline.process_item(dict(BRUTES[0], note=5.0))
    recettes = faux_mongo["marmiton"]["recettes"]
    assert recettes.count_documents({"id": "21369"}) == 1
    assert recettes.find_one({"id": "21369"})["note"] == 5.0                  # version la plus récente
    stats = spider.crawler.stats
    assert stats.get_value("mongo/recettes_ajoutees") == 1
    assert stats.get_value("mongo/recettes_mises_a_jour") == 1


def test_index_unique_sur_id(pipeline, faux_mongo):
    infos = faux_mongo["marmiton"]["recettes"].index_information()
    assert any(index.get("unique") and index["key"] == [("id", 1)] for index in infos.values())


def test_notee_dans_redis_apres_mongo(pipeline, spider):
    assert not spider.redis.sismember(CLE_VUES, "21369")
    pipeline.process_item(dict(BRUTES[0]))
    assert spider.redis.sismember(CLE_VUES, "21369")


def test_redis_reconstruit_depuis_mongo(spider, faux_mongo):
    """Redis a perdu sa mémoire, Mongo a 5 recettes : au démarrage on recopie les 5 id."""
    faux_mongo["marmiton"]["recettes"].insert_many([{"id": r["id"]} for r in BRUTES])
    pipeline = MongoPipeline(spider.crawler, "mongodb://faux", "marmiton")
    pipeline.connecter = lambda: faux_mongo
    pipeline.open_spider()
    assert spider.redis.scard(CLE_VUES) == 5
    assert spider.crawler.stats.get_value("redis/reconstruit_depuis_mongo") == 5


def test_total_en_fin_de_crawl(pipeline, spider):
    for brute in BRUTES:
        pipeline.process_item(dict(brute))
    pipeline.close_spider()
    assert spider.crawler.stats.get_value("mongo/total_recettes") == 5


# ------------------------------------------------------------ étape 3c : le rapport
def test_rapport_ok_enregistre_dans_mongo(pipeline, spider, faux_mongo):
    for brute in BRUTES:
        pipeline.process_item(dict(brute))
    pipeline.close_spider()
    pipeline.ecrire_rapport(spider, "finished")
    rapports = list(faux_mongo["marmiton"]["rapports_scraping"].find())
    assert len(rapports) == 1
    assert rapports[0]["statut"] == "OK"
    assert rapports[0]["recettes_ajoutees"] == 5
    assert rapports[0]["total_recettes"] == 5


def test_rapport_probleme_si_alerte():
    stats = {"alertes/redis_indisponible": 1, "recettes/extraites": 3}
    rapport = construire_rapport(stats, "finished", ["courgette"])
    assert rapport["statut"] == "PROBLÈME"
    assert rapport["alertes"] == ["redis_indisponible"]


def test_rapport_probleme_si_erreurs():
    rapport = construire_rapport({"log_count/ERROR": 2}, "finished", ["courgette"])
    assert rapport["statut"] == "PROBLÈME"
    assert rapport["erreurs"] == 2


def test_rapport_probleme_si_crawl_interrompu():
    rapport = construire_rapport({}, "shutdown", ["courgette"])     # Ctrl+C par exemple
    assert rapport["statut"] == "PROBLÈME"
