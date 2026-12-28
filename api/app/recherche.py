"""Traduit une recherche du contrat (docs/contrats.md) en requête Elasticsearch, et la réponse en retour."""

# Où chercher les mots tapés. ^3 = compte 3 fois plus dans le score.
# Pas les étapes : "four" ou "casserole" ramèneraient presque toutes les recettes.
CHAMPS_CHERCHES = ["titre^3", "type_plat.texte^2", "tags^2", "ingredients"]

# Les filtres à cocher, ceux qui ont des compteurs
FILTRES_A_COCHER = ["categorie", "type_plat", "difficulte", "cout"]

# La version courte d'une recette
CHAMPS_CARTE = ["id", "titre", "image", "categorie", "type_plat", "note", "nb_avis", "temps_total", "difficulte"]

# Pour chaque tri : (champ Elasticsearch, sens)
TRIS = {
    "pertinence": ("_score", "desc"),
    "note_desc": ("note", "desc"),
    "note_asc": ("note", "asc"),
    "date_desc": ("date_publication", "desc"),
    "temps_asc": ("temps_total", "asc"),
    "temps_desc": ("temps_total", "desc"),
    "avis_desc": ("nb_avis", "desc"),
}

NB_MAX_TYPES_PLAT = 1000        # largement assez pour lister tous les types de plat


def construire_requete(q, a_cocher, note_min, temps_max, tri, page, taille):
    """`a_cocher` : les cases cochées, par exemple {"difficulte": ["Facile"], "cout": [], ...}"""
    # 1. Le texte : chaque mot doit être quelque part, pas forcément tous dans le même champ
    if q:
        texte = {"multi_match": {"query": q, "fields": CHAMPS_CHERCHES, "type": "cross_fields", "operator": "and"}}
    else:
        texte = {"match_all": {}}

    # 2. Les intervalles (gte = supérieur ou égal, lte = inférieur ou égal)
    intervalles = []
    if note_min is not None:
        intervalles.append({"range": {"note": {"gte": note_min}}})
    if temps_max is not None:
        intervalles.append({"range": {"temps_total": {"lte": temps_max}}})

    # 3. Les cases cochées. "terms" = une valeur OU une autre ; plusieurs "terms" = ET
    coches = {champ: {"terms": {champ: valeurs}} for champ, valeurs in a_cocher.items() if valeurs}

    # 4. Les compteurs : pour chaque filtre, on applique tous les AUTRES filtres, mais pas lui-même
    compteurs = {}
    for champ in FILTRES_A_COCHER:
        autres = [condition for autre, condition in coches.items() if autre != champ]
        compteurs[champ] = {
            "filter": {"bool": {"filter": autres}},
            "aggs": {"valeurs": {"terms": {"field": champ, "size": NB_MAX_TYPES_PLAT}}},
        }

    champ_tri, sens = TRIS[tri]
    return {
        "query": {"bool": {"must": texte, "filter": intervalles}},
        "aggs": compteurs,
        # post_filter = filtre les résultats APRÈS le calcul des compteurs, sans les modifier
        "post_filter": {"bool": {"filter": list(coches.values())}},
        # En cas d'égalité : plus d'avis d'abord, puis l'id, pour un ordre toujours identique
        "sort": [{champ_tri: sens}, {"nb_avis": "desc"}, {"id": "asc"}],
        "from": (page - 1) * taille,
        "size": taille,
        "source": CHAMPS_CARTE,
        "track_total_hits": True,        # le vrai total (sinon Elasticsearch s'arrête à 10 000)
    }


def construire_reponse(reponse_es, page, taille):
    return {
        "total": reponse_es["hits"]["total"]["value"],
        "page": page,
        "taille": taille,
        "resultats": [hit["_source"] for hit in reponse_es["hits"]["hits"]],
        "filtres": {
            champ: {v["key"]: v["doc_count"] for v in reponse_es["aggregations"][champ]["valeurs"]["buckets"]}
            for champ in FILTRES_A_COCHER
        },
        "depuis_cache": False,
    }
