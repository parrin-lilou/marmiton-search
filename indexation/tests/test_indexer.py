"""Tests de l'indexeur SANS Elasticsearch : faux Mongo (mongomock), pas besoin de Docker."""
import json
from pathlib import Path

import mongomock
import pytest

from indexeur.indexer import lire_recettes, recette_vers_action
from indexeur.mapping import MAPPING, NOM_INDEX

PROPRES = json.loads((Path(__file__).parent / "donnees" / "recettes_propres.json").read_text(encoding="utf-8"))


@pytest.fixture
def collection():
    collection = mongomock.MongoClient()["marmiton"]["recettes"]
    collection.insert_many([dict(r) for r in PROPRES])
    return collection


def test_l_id_marmiton_devient_l_id_du_document():
    """C'est ce qui évite les doublons : même id = le document est remplacé."""
    action = recette_vers_action(PROPRES[0])
    assert action["_index"] == NOM_INDEX
    assert action["_id"] == "21369"
    assert action["_source"] == PROPRES[0]


def test_lire_enleve_l_id_interne_de_mongo(collection):
    """Mongo ajoute un champ _id (ObjectId) qu'Elasticsearch refuserait."""
    assert "_id" not in next(iter(lire_recettes(collection)))


def test_lire_tout(collection):
    assert len(list(lire_recettes(collection))) == 5


def test_lire_seulement_depuis_une_date(collection):
    """La date elle-même est comprise : deux recettes peuvent être scrapées à la même seconde."""
    ids = [r["id"] for r in lire_recettes(collection, depuis="2026-12-28T12:00:03+00:00")]
    assert ids == ["22082", "22983"]


def test_tous_les_champs_du_contrat_sont_dans_le_mapping():
    assert set(MAPPING["properties"]) == set(PROPRES[0])
