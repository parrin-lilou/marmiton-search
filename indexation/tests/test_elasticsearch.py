"""Tests avec un VRAI Elasticsearch (docker compose up -d elasticsearch).

S'il est éteint, ces tests sont ignorés ("skipped"). Ils utilisent un index à part,
`recettes_test`, supprimé à la fin : l'index `recettes` n'est jamais touché.
"""
import json
from pathlib import Path

import mongomock
import pytest
from elasticsearch import Elasticsearch

from indexeur import indexer

PROPRES = json.loads((Path(__file__).parent / "donnees" / "recettes_propres.json").read_text(encoding="utf-8"))
INDEX_TEST = "recettes_test"


@pytest.fixture
def es():
    es = Elasticsearch(indexer.ELASTICSEARCH_URL, request_timeout=30)
    if not es.ping():
        pytest.skip("Elasticsearch éteint : docker compose up -d elasticsearch")
    es.indices.delete(index=INDEX_TEST, ignore_unavailable=True)
    yield es
    es.indices.delete(index=INDEX_TEST, ignore_unavailable=True)
    es.close()


@pytest.fixture
def collection():
    collection = mongomock.MongoClient()["marmiton"]["recettes"]
    collection.insert_many([dict(r) for r in PROPRES])
    return collection


@pytest.fixture
def synchro(es, collection):
    synchro = indexer.Synchronisation(es, collection, index=INDEX_TEST)
    synchro.un_passage()
    return synchro


def ids_trouves(es, requete):
    reponse = es.search(index=INDEX_TEST, query=requete, size=50)
    return {hit["_id"] for hit in reponse["hits"]["hits"]}


def test_toutes_les_recettes_sont_indexees(synchro, es):
    assert es.count(index=INDEX_TEST)["count"] == 5


def test_reindexer_ne_cree_pas_de_doublon(synchro, es, collection):
    """Une recette modifiée dans Mongo est REMPLACÉE, même après un redémarrage de l'indexeur."""
    collection.update_one({"id": "21369"}, {"$set": {"note": 1.5}})
    indexer.Synchronisation(es, collection, index=INDEX_TEST).un_passage()
    assert es.count(index=INDEX_TEST)["count"] == 5
    assert es.get(index=INDEX_TEST, id="21369")["_source"]["note"] == 1.5


def test_passage_suivant_ne_prend_que_les_nouvelles(synchro, es, collection):
    collection.insert_one(dict(PROPRES[0], id="999", date_scraping="2026-12-28T13:00:00+00:00"))
    indexees, erreurs = synchro.un_passage()
    # 2 = la nouvelle + la dernière déjà vue (sa date est comprise, voir lire_recettes)
    assert (indexees, erreurs) == (2, 0)
    assert es.count(index=INDEX_TEST)["count"] == 6


def test_index_supprime_est_reconstruit_en_entier(synchro, es):
    es.indices.delete(index=INDEX_TEST)
    synchro.un_passage()
    assert es.count(index=INDEX_TEST)["count"] == 5
    assert es.indices.get_mapping(index=INDEX_TEST)[INDEX_TEST]["mappings"]["properties"]["categorie"]["type"] == "keyword"


def test_une_recette_illisible_ne_bloque_pas_les_autres(es, collection):
    collection.insert_one(dict(PROPRES[0], id="999", note="pas un nombre"))
    indexees, erreurs = indexer.Synchronisation(es, collection, index=INDEX_TEST).un_passage()
    assert (indexees, erreurs) == (5, 1)


@pytest.mark.parametrize("texte", ["courgette", "COURGETTES", "gratin courgette"])
def test_recherche_singulier_pluriel_majuscules(synchro, es, texte):
    assert "22983" in ids_trouves(es, {"match": {"titre": texte}})     # "Gratin de Courgettes à la viande"


@pytest.mark.parametrize("texte", ["crème fraîche", "creme fraiche"])
def test_recherche_sans_les_accents(synchro, es, texte):
    assert "17226" in ids_trouves(es, {"match": {"ingredients": {"query": texte, "operator": "and"}}})


@pytest.mark.parametrize("texte", ["œuf", "oeufs"])
def test_recherche_oe_colle(synchro, es, texte):
    assert "17226" in ids_trouves(es, {"match": {"ingredients": texte}})       # "2 oeufs entiers"


def test_recherche_apostrophe(synchro, es):
    assert "22983" in ids_trouves(es, {"match": {"etapes": "oignon"}})         # "la moitié de l'oignon"


def test_les_petits_mots_sont_ignores(synchro, es):
    assert ids_trouves(es, {"match": {"titre": "de la"}}) == set()


def test_filtres_exacts_et_intervalles(synchro, es):
    requete = {"bool": {"filter": [
        {"term": {"categorie": "Entrée"}},
        {"term": {"difficulte": "Très facile"}},
        {"range": {"temps_total": {"lte": 30}}},
    ]}}
    assert ids_trouves(es, requete) == {"21369", "21864"}


def test_type_plat_filtre_et_texte(synchro, es):
    assert ids_trouves(es, {"term": {"type_plat": "gratin de légumes"}}) == {"22983"}
    assert ids_trouves(es, {"match": {"type_plat.texte": "légume"}}) == {"22983"}
