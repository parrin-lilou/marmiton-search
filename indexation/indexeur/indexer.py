"""L'indexeur : recopie les recettes propres de Mongo vers Elasticsearch, en continu.

  1. au démarrage : crée l'index si besoin et envoie TOUTES les recettes
  2. ensuite, toutes les 30 secondes : envoie seulement les recettes scrapées depuis la dernière fois

Lancer sur ton ordinateur (depuis le dossier indexation/) :
  python -m indexeur.indexer              -> tourne en continu (Ctrl+C pour arrêter)
  python -m indexeur.indexer --une-fois   -> un seul passage puis s'arrête
"""
import logging
import os
import sys
import time

import pymongo
from elasticsearch import ApiError, BadRequestError, Elasticsearch, TransportError
from elasticsearch.helpers import streaming_bulk

from indexeur.mapping import MAPPING, NOM_INDEX, REGLAGES

# Sur ton ordinateur : localhost. Dans Docker : le nom des services (voir docker-compose.yml)
MONGO_URL = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
ELASTICSEARCH_URL = os.environ.get("ELASTICSEARCH_URL", "http://localhost:9200")
INTERVALLE_SECONDES = int(os.environ.get("INTERVALLE_SECONDES", "30"))

journal = logging.getLogger("indexeur")


def lire_recettes(collection, depuis=None):
    """Lit les recettes propres dans Mongo, de la plus ancienne à la plus récente.

    `depuis` : seulement celles scrapées à partir de cette date (comprise). On compare des textes,
    et ça marche car toutes les dates ont le même format : "2026-12-28T12:00:00+00:00".
    """
    filtre = {"date_scraping": {"$gte": depuis}} if depuis else {}
    # {"_id": 0} : sans l'identifiant interne de Mongo, inutile pour Elasticsearch
    return collection.find(filtre, {"_id": 0}).sort("date_scraping", 1)


def recette_vers_action(recette, index=NOM_INDEX):
    """Prépare l'envoi : l'id Marmiton devient l'id du document, donc jamais de doublon."""
    return {"_index": index, "_id": recette["id"], "_source": recette}


class Synchronisation:
    def __init__(self, es, collection, index=NOM_INDEX):
        self.es = es
        self.collection = collection
        self.index = index
        self.derniere_date = None        # None = tout envoyer au prochain passage

    def creer_index(self):
        """Crée l'index avec notre mapping s'il n'existe pas encore."""
        if self.es.indices.exists(index=self.index):
            return
        try:
            self.es.indices.create(index=self.index, settings=REGLAGES, mappings=MAPPING)
            journal.info("Index '%s' créé", self.index)
        except BadRequestError as erreur:
            # Un autre indexeur l'a créé juste avant nous : pas grave
            if erreur.error != "resource_already_exists_exception":
                raise
        self.derniere_date = None        # index neuf = vide : il faut tout renvoyer

    def un_passage(self):
        """Envoie les recettes nouvelles. Renvoie (nombre indexées, nombre en erreur)."""
        self.creer_index()
        derniere_date = self.derniere_date
        indexees = erreurs = 0

        def actions():
            nonlocal derniere_date
            for recette in lire_recettes(self.collection, self.derniere_date):
                derniere_date = recette["date_scraping"]
                yield recette_vers_action(recette, self.index)

        # "bulk" = envoi par paquets de 500, bien plus rapide qu'une requête par recette
        for ok, resultat in streaming_bulk(self.es, actions(), max_retries=3, raise_on_error=False):
            if ok:
                indexees += 1
            else:                        # une recette refusée ne bloque pas les autres
                erreurs += 1
                journal.error("Recette refusée par Elasticsearch : %s", resultat)

        self.es.indices.refresh(index=self.index)      # rend les recettes cherchables tout de suite
        self.derniere_date = derniere_date             # seulement si tout l'envoi s'est bien passé
        return indexees, erreurs


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")
    logging.getLogger("elastic_transport").setLevel(logging.ERROR)   # une ligne par requête : trop bavard
    une_fois = "--une-fois" in sys.argv[1:]

    es = Elasticsearch(ELASTICSEARCH_URL, request_timeout=30)
    collection = pymongo.MongoClient(MONGO_URL, serverSelectionTimeoutMS=5000)["marmiton"]["recettes"]
    synchro = Synchronisation(es, collection)
    total_affiche = None

    while True:
        try:
            _, erreurs = synchro.un_passage()
            total = es.count(index=NOM_INDEX)["count"]
            if total != total_affiche:                 # on n'écrit que quand quelque chose change
                journal.info("%d recettes cherchables dans Elasticsearch", total)
                total_affiche = total
            if une_fois:
                sys.exit(1 if erreurs else 0)
        except (pymongo.errors.PyMongoError, ApiError, TransportError) as erreur:
            # Mongo ou Elasticsearch éteint : on réessaiera au prochain passage
            journal.error("Mongo ou Elasticsearch ne répond pas : %s", erreur)
            total_affiche = None                       # pour réafficher le total quand ça remarche
            if une_fois:
                sys.exit(1)
        time.sleep(INTERVALLE_SECONDES)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:            # Ctrl+C
        pass
