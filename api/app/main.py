"""L'API : reçoit les recherches de l'interface, interroge Elasticsearch, répond en JSON.

Trois adresses, décrites dans docs/contrats.md :
  GET /recherche                  -> la page de résultats
  GET /recettes/{id}              -> la fiche d'une recette
  GET /recettes/{id}/similaires   -> les recettes qui lui ressemblent (étape 7)

Lancer sur ton ordinateur (depuis le dossier api/) :
  uvicorn app.main:app --reload      -> puis ouvrir http://localhost:8000/docs
"""
import os
from typing import Annotated, Literal

import redis
from elasticsearch import Elasticsearch, NotFoundError, TransportError
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.cache import CacheRecherches, cle_de_cache
from app.modeles import Erreur, PageDeResultats, Recette, RecettesSimilaires
from app.recherche import (construire_reponse, construire_requete, construire_requete_similaires,
                           lire_mots_inconnus, requete_mots_inconnus)

# Sur ton ordinateur : localhost. Dans Docker : le nom des services (voir docker-compose.yml)
ELASTICSEARCH_URL = os.environ.get("ELASTICSEARCH_URL", "http://localhost:9200")
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
NOM_INDEX = "recettes"
DERNIERE_RECETTE = 10_000        # Elasticsearch refuse d'aller plus loin dans les pages

es = Elasticsearch(ELASTICSEARCH_URL, request_timeout=10)
# Attente courte : si Redis est éteint, on ne veut pas bloquer la recherche
cache = CacheRecherches(redis.Redis.from_url(
    REDIS_URL, decode_responses=True, socket_connect_timeout=1, socket_timeout=1))

app = FastAPI(title="Marmiton Search", description="Recherche de recettes. Le contrat : docs/contrats.md")

# L'interface aura une autre adresse que l'API : sans cette autorisation, le navigateur bloquerait ses appels.
# "*" = tout le monde. Sans risque ici : l'API ne fait que lire des recettes publiques.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"])


@app.exception_handler(TransportError)
def elasticsearch_eteint(requete: Request, erreur: TransportError):
    return JSONResponse(status_code=503, content={"detail": "Elasticsearch ne répond pas. Réessaie dans un instant."})


def index_absent():
    return HTTPException(503, "L'index des recettes n'existe pas encore : l'indexeur (étape 4) est-il lancé ?")


@app.get("/recherche", response_model=PageDeResultats, responses={503: {"model": Erreur}})
def rechercher(
    q: Annotated[str, Query(max_length=200, description="Texte libre. Vide = toutes les recettes")] = "",
    # list[str] = paramètre répétable : ?cout=Moyen&cout=Assez cher
    categorie: Annotated[list[str], Query()] = [],
    type_plat: Annotated[list[str], Query()] = [],
    difficulte: Annotated[list[str], Query()] = [],
    cout: Annotated[list[str], Query()] = [],
    note_min: Annotated[float | None, Query(ge=0, le=5)] = None,
    temps_max: Annotated[int | None, Query(ge=0, description="En minutes")] = None,
    tri: Literal["pertinence", "note_desc", "note_asc", "date_desc",
                 "temps_asc", "temps_desc", "avis_desc"] = "pertinence",
    page: Annotated[int, Query(ge=1)] = 1,
    taille: Annotated[int, Query(ge=1, le=100)] = 20,
):
    """La page de résultats : les recettes, leur nombre, et les compteurs des filtres."""
    if page * taille > DERNIERE_RECETTE:
        raise HTTPException(422, f"On ne peut pas aller au-delà de la {DERNIERE_RECETTE}e recette.")

    q = " ".join(q.lower().split())  # minuscules + espaces en trop supprimés
    a_cocher = {"categorie": categorie, "type_plat": type_plat, "difficulte": difficulte, "cout": cout}
    a_cocher = {champ: [v for v in valeurs if v] for champ, valeurs in a_cocher.items()}    # ignore ?cout=
    autres = {"q": q, "note_min": note_min, "temps_max": temps_max, "tri": tri, "page": page, "taille": taille}

    # 1. Déjà cherché il y a moins de 10 minutes ?
    cle = cle_de_cache(a_cocher | autres)
    gardee = cache.lire(cle)
    if gardee:
        return gardee | {"depuis_cache": True}

    # 2. Sinon, on demande à Elasticsearch
    try:
        reponse_es = es.search(index=NOM_INDEX, **construire_requete(a_cocher=a_cocher, **autres))
        reponse = construire_reponse(reponse_es, page, taille)

        # 3. Rien trouvé ? Si un mot n'existe dans aucune recette, c'est sans doute une faute de frappe :
        #    on recommence en acceptant des mots proches ("corgette" trouve "courgette")
        if q and not reponse["total"]:
            inconnus = lire_mots_inconnus(es.search(index=NOM_INDEX, **requete_mots_inconnus(q)))
            if inconnus:
                requete = construire_requete(a_cocher=a_cocher, inconnus=inconnus, **autres)
                reponse_es = es.search(index=NOM_INDEX, **requete)
                approximatif = reponse_es["hits"]["total"]["value"] > 0
                reponse = construire_reponse(reponse_es, page, taille, approximatif)
    except NotFoundError:
        raise index_absent()

    # 4. On garde la réponse pour la prochaine fois. Pas si elle est vide : au tout premier
    #    lancement, les recettes arrivent peu à peu, on ne veut pas répondre "rien" pendant 10 minutes
    if reponse["total"]:
        cache.garder(cle, reponse)
    return reponse


def chercher_fiche(id):
    """La recette telle qu'elle est dans Elasticsearch. Erreur 404 si elle n'existe pas."""
    try:
        return es.get(index=NOM_INDEX, id=id)["_source"]
    except NotFoundError as erreur:
        if "found" in erreur.body:                   # l'index existe, mais pas cette recette
            raise HTTPException(404, f"Aucune recette avec l'id {id}.")
        raise index_absent()


@app.get("/recettes/{id}", response_model=Recette, responses={404: {"model": Erreur}, 503: {"model": Erreur}})
def fiche_recette(id: str):
    """La fiche complète d'une recette."""
    return chercher_fiche(id)


@app.get("/recettes/{id}/similaires", response_model=RecettesSimilaires,
         responses={404: {"model": Erreur}, 503: {"model": Erreur}})
def recettes_similaires(id: str, taille: Annotated[int, Query(ge=1, le=20)] = 4):
    """Les recettes qui ressemblent à celle-ci (titre, type de plat, tags), la plus proche d'abord."""
    chercher_fiche(id)                               # pour répondre 404 si l'id n'existe pas
    reponse_es = es.search(index=NOM_INDEX, **construire_requete_similaires(id, NOM_INDEX, taille))
    return {"resultats": [hit["_source"] for hit in reponse_es["hits"]["hits"]]}
