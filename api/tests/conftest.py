"""Préparation commune aux tests de l'API.

Les recherches sont testées avec un VRAI Elasticsearch (docker compose up -d elasticsearch).
S'il est éteint, ces tests sont ignorés ("skipped"). Ils utilisent un index à part,
`recettes_test_api`, supprimé à la fin : l'index `recettes` n'est jamais touché.
Redis, lui, est remplacé par un faux (fakeredis).
"""
import json
import sys
from pathlib import Path

import fakeredis
import pytest
from elasticsearch import Elasticsearch
from elasticsearch.helpers import bulk
from fastapi.testclient import TestClient

from app import main
from app.cache import CacheRecherches

# On réutilise le mapping et les recettes d'essai de l'étape 4 : l'API est donc testée avec
# exactement le même index que celui que crée l'indexeur.
INDEXATION = Path(__file__).parents[2] / "indexation"
sys.path.append(str(INDEXATION))
from indexeur.mapping import MAPPING, REGLAGES  # noqa: E402

PROPRES = json.loads((INDEXATION / "tests" / "donnees" / "recettes_propres.json").read_text(encoding="utf-8"))
INDEX_TEST = "recettes_test_api"

# Les ids des recettes d'essai, avec un nom plus parlant
VELOUTE, TARTE_THON, TIMBALES, TARTE_CITRON, GRATIN, MYSTERE = "21369", "17226", "21864", "22082", "22983", "999"

# Une 6e recette, avec tout ce qui a le droit d'être vide dans le contrat
PRESQUE_VIDE = {champ: None for champ in PROPRES[0]} | {
    "id": "999", "url": "https://www.marmiton.org/recettes/recette_mystere_999.aspx", "titre": "Plat mystère",
    "ingredients": [], "etapes": [], "tags": [], "date_scraping": "2026-12-28T12:00:05+00:00",
}


@pytest.fixture(scope="session")
def index_de_test():
    """Crée l'index une seule fois pour tous les tests : ils ne font que le lire."""
    es = Elasticsearch(main.ELASTICSEARCH_URL, request_timeout=30)
    if not es.ping():
        pytest.skip("Elasticsearch éteint : docker compose up -d elasticsearch")
    es.indices.delete(index=INDEX_TEST, ignore_unavailable=True)
    es.indices.create(index=INDEX_TEST, settings=REGLAGES, mappings=MAPPING)
    bulk(es, [{"_index": INDEX_TEST, "_id": r["id"], "_source": r} for r in PROPRES + [PRESQUE_VIDE]], refresh=True)
    yield es
    es.indices.delete(index=INDEX_TEST, ignore_unavailable=True)
    es.close()


@pytest.fixture
def faux_redis(monkeypatch):
    faux = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(main, "cache", CacheRecherches(faux))
    return faux


@pytest.fixture
def client(index_de_test, faux_redis, monkeypatch):
    """Un faux navigateur qui appelle l'API, branchée sur l'index de test."""
    monkeypatch.setattr(main, "es", index_de_test)
    monkeypatch.setattr(main, "NOM_INDEX", INDEX_TEST)
    return TestClient(main.app)
