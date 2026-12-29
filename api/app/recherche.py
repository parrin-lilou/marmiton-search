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

# Étape 7. Nombre de fautes acceptées, selon la longueur du mot : 0 jusqu'à 3 lettres, 1 de 4 à 7, 2 à partir de 8.
# Une faute = une lettre ajoutée, oubliée ou remplacée, ou deux lettres voisines inversées.
FAUTES_ACCEPTEES = "AUTO:4,8"

# Étape 7. Ce qui fait que deux recettes se ressemblent.
# Pas les ingrédients : "2 cuillères à soupe" rapprocherait des recettes sans rapport. Les tags suffisent.
CHAMPS_RESSEMBLANCE = ["titre", "type_plat.texte", "tags"]


def texte_exact(mots):
    """Chaque mot doit être quelque part, pas forcément tous dans le même champ."""
    return {"multi_match": {"query": mots, "fields": CHAMPS_CHERCHES, "type": "cross_fields", "operator": "and"}}


def texte_avec_fautes(q, inconnus):
    """Comme texte_exact, mais les mots `inconnus` ont le droit d'être mal écrits. Les autres restent exacts."""
    connus = " ".join(mot for mot in q.split() if mot not in inconnus)
    conditions = [texte_exact(connus)] if connus else []
    for mot in inconnus:
        conditions.append({"multi_match": {
            "query": mot, "fields": CHAMPS_CHERCHES, "operator": "and", "fuzziness": FAUTES_ACCEPTEES}})
    return {"bool": {"must": conditions}}


def requete_mots_inconnus(q):
    """Demande, pour chaque mot de q, combien de recettes le contiennent. On ne veut que ces nombres (size 0)."""
    mots = {mot: texte_exact(mot) for mot in q.split()}
    # Un petit mot ("de", "la") ne compte pas : l'analyseur l'enlève. "all" = il est alors dans toutes les recettes
    for condition in mots.values():
        condition["multi_match"]["zero_terms_query"] = "all"
    return {"size": 0, "aggs": {"mots": {"filters": {"filters": mots}}}}


def lire_mots_inconnus(reponse_es):
    """Les mots qui ne sont dans aucune recette : sans doute des fautes de frappe."""
    return [mot for mot, nombre in reponse_es["aggregations"]["mots"]["buckets"].items() if nombre["doc_count"] == 0]


def construire_requete(q, a_cocher, note_min, temps_max, tri, page, taille, inconnus=()):
    """`a_cocher` : les cases cochées, par exemple {"difficulte": ["Facile"], "cout": [], ...}
    `inconnus` : les mots de q à chercher en acceptant des fautes (étape 7)
    """
    # 1. Le texte
    if not q:
        texte = {"match_all": {}}
    elif inconnus:
        texte = texte_avec_fautes(q, inconnus)
    else:
        texte = texte_exact(q)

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


def construire_requete_similaires(id, index, taille):
    """Étape 7 : "more like this" = prends les mots les plus parlants de cette recette, et trouve
    les autres recettes qui en ont le plus. Un mot rare (thon) compte plus qu'un mot courant (sel).
    """
    return {
        "query": {"more_like_this": {
            "fields": CHAMPS_RESSEMBLANCE,
            "like": [{"_index": index, "_id": id}],      # Elasticsearch ne renvoie jamais la recette elle-même
            "min_term_freq": 1,          # un mot présent une seule fois dans la recette compte déjà
            "min_doc_freq": 2,           # un mot qui n'est dans aucune autre recette ne sert à rien
        }},
        "size": taille,
        "source": CHAMPS_CARTE,
    }


def construire_reponse(reponse_es, page, taille, approximatif=False):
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
        "approximatif": approximatif,
    }
