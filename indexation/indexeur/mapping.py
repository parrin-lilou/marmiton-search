"""Le "mapping" : dit à Elasticsearch de quel type est chaque champ d'une recette.

Il suit docs/contrats.md. Trois familles :
  - text    : découpé en mots, pour la recherche ("courgettes" trouve "Gratin de courgette")
  - keyword : gardé tel quel, pour les filtres (categorie = "Dessert", exactement)
  - nombres et dates : pour les intervalles et les tris (moins de 30 minutes, mieux notées...)
"""

NOM_INDEX = "recettes"

# L'analyseur : ce que subit un texte avant d'être rangé dans l'index.
# La recherche tapée par l'utilisateur subit la MÊME chose, donc les deux se correspondent.
#   "De l'œuf, des Courgettes" -> ["oeuf", "courget"]
REGLAGES = {
    "number_of_replicas": 0,             # pas de copie de secours : on n'a qu'un seul serveur
    "analysis": {
        "filter": {
            # l'oignon -> oignon ; d'ail -> ail
            "elision_francaise": {
                "type": "elision",
                "articles_case": True,   # marche aussi avec une majuscule : L'oignon
                "articles": ["l", "m", "t", "qu", "n", "s", "j", "d", "c",
                             "jusqu", "quoiqu", "lorsqu", "puisqu"],
            },
            # enlève les petits mots : de, la, les, au...
            "mots_vides_francais": {"type": "stop", "stopwords": "_french_"},
            # garde le début du mot : courgette et courgettes -> courget
            "racine_francaise": {"type": "stemmer", "language": "light_french"},
        },
        "analyzer": {
            "francais": {
                "tokenizer": "standard",             # 1. coupe le texte en mots
                "filter": [
                    "elision_francaise",             # 2. enlève l', d', qu'...
                    "lowercase",                     # 3. tout en minuscules
                    "mots_vides_francais",           # 4. enlève les petits mots
                    "asciifolding",                  # 5. enlève les accents ; œ -> oe
                    "racine_francaise",              # 6. singulier = pluriel
                ],
            },
        },
    },
}

TEXTE = {"type": "text", "analyzer": "francais"}
FILTRE = {"type": "keyword"}
ENTIER = {"type": "integer"}
# Juste gardé pour l'affichage : on ne cherche pas dedans
AFFICHAGE = {"type": "keyword", "index": False, "doc_values": False}

MAPPING = {
    # Un champ absent de cette liste est gardé, mais pas cherchable (Elasticsearch ne devine rien)
    "dynamic": False,
    "properties": {
        "id": FILTRE,
        "url": AFFICHAGE,
        "titre": TEXTE,
        "categorie": FILTRE,
        # Les deux usages : type_plat pour filtrer, type_plat.texte pour chercher
        "type_plat": {"type": "keyword", "fields": {"texte": TEXTE}},
        "temps_preparation": ENTIER,
        "temps_cuisson": ENTIER,
        "temps_total": ENTIER,
        "portions": ENTIER,
        "ingredients": TEXTE,
        "etapes": TEXTE,
        "tags": TEXTE,
        "note": {"type": "float"},
        "nb_avis": ENTIER,
        "difficulte": FILTRE,
        "cout": FILTRE,
        "auteur": FILTRE,
        "image": AFFICHAGE,
        "date_publication": {"type": "date"},
        "date_scraping": {"type": "date"},
    },
}
