"""Que se passe-t-il quand un service est éteint ? (tests sans Docker, sauf le premier et le dernier)"""
import json

import pytest
import redis
from elasticsearch import Elasticsearch
from fastapi.testclient import TestClient

from app import main
from app.cache import CacheRecherches, cle_de_cache

ADRESSE_MORTE = "localhost:1"        # personne n'écoute sur ce port


def test_redis_eteint_la_recherche_marche_quand_meme(client, monkeypatch):
    monkeypatch.setattr(main, "cache", CacheRecherches(redis.Redis.from_url(f"redis://{ADRESSE_MORTE}")))
    for _ in range(2):
        reponse = client.get("/recherche?q=tarte")
        assert reponse.status_code == 200
        assert reponse.json()["depuis_cache"] is False


@pytest.mark.parametrize("adresse", ["/recherche", "/recettes/22983", "/recettes/22983/similaires"])
def test_elasticsearch_eteint_503(faux_redis, monkeypatch, adresse):
    monkeypatch.setattr(main, "es", Elasticsearch(f"http://{ADRESSE_MORTE}", max_retries=0))
    reponse = TestClient(main.app).get(adresse)
    assert reponse.status_code == 503
    assert "Elasticsearch" in reponse.json()["detail"]


@pytest.mark.parametrize("adresse", ["/recherche", "/recettes/22983", "/recettes/22983/similaires"])
def test_index_pas_encore_cree_503(client, monkeypatch, adresse):
    monkeypatch.setattr(main, "NOM_INDEX", "index_qui_n_existe_pas")
    reponse = client.get(adresse)
    assert reponse.status_code == 503
    assert "indexeur" in reponse.json()["detail"]


def test_une_reponse_gardee_avant_l_etape_7_reste_lisible(client, faux_redis):
    """Juste après la mise à jour, Redis contient encore des réponses sans "approximatif"."""
    client.get("/recherche?q=tarte")
    [cle] = faux_redis.keys("recherche:*")
    ancienne = json.loads(faux_redis.get(cle))
    ancienne.pop("approximatif", None)
    faux_redis.set(cle, json.dumps(ancienne))
    reponse = client.get("/recherche?q=tarte")
    assert reponse.status_code == 200
    assert (reponse.json()["depuis_cache"], reponse.json()["approximatif"]) == (True, False)


def test_cle_de_cache_lisible_et_triee():
    assert cle_de_cache({"q": "tarte", "cout": ["Moyen", "Bon marché"], "note_min": None, "page": 1}) == \
        "recherche:cout=Bon+march%C3%A9&cout=Moyen&page=1&q=tarte"


def test_une_page_web_d_une_autre_adresse_peut_appeler_l_api():
    """L'interface (étape 6) aura une autre adresse : sans CORS, le navigateur bloquerait."""
    reponse = TestClient(main.app).get("/openapi.json", headers={"Origin": "http://localhost:3000"})
    assert reponse.headers["access-control-allow-origin"] == "*"
