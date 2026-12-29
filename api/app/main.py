"""L'API : reçoit les recherches de l'interface, interroge Elasticsearch, répond en JSON.

Deux adresses, décrites dans docs/contrats.md :
  GET /recherche       -> la page de résultats
  GET /recettes/{id}   -> la fiche d'une recette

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
from app.modeles import Erreur, PageDeResultats, Recette
from app.recherche import construire_reponse, construire_requete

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
    except NotFoundError:
        raise index_absent()
    reponse = construire_reponse(reponse_es, page, taille)

    # 3. On garde la réponse pour la prochaine fois. Pas si elle est vide : au tout premier
    #    lancement, les recettes arrivent peu à peu, on ne veut pas répondre "rien" pendant 10 minutes
    if reponse["total"]:
        cache.garder(cle, reponse)
    return reponse


@app.get("/recettes/{id}", response_model=Recette, responses={404: {"model": Erreur}, 503: {"model": Erreur}})
def fiche_recette(id: str):
    """La fiche complète d'une recette."""
    try:
        return es.get(index=NOM_INDEX, id=id)["_source"]
    except NotFoundError as erreur:
        if "found" in erreur.body:                   # l'index existe, mais pas cette recette
            raise HTTPException(404, f"Aucune recette avec l'id {id}.")
        raise index_absent()
