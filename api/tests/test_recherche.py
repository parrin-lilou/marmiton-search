"""GET /recherche, vérifié règle par règle d'après docs/contrats.md (vrai Elasticsearch)."""
import pytest

from tests.conftest import INDEX_TEST

VELOUTE, TARTE_THON, TIMBALES, TARTE_CITRON, GRATIN, MYSTERE = "21369", "17226", "21864", "22082", "22983", "999"


def chercher(client, **parametres):
    reponse = client.get("/recherche", params=parametres)
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


def ids(reponse):
    return [recette["id"] for recette in reponse["resultats"]]


# --- La forme de la réponse ---

def test_sans_parametre_renvoie_toutes_les_recettes(client):
    reponse = chercher(client)
    assert (reponse["total"], reponse["page"], reponse["taille"]) == (6, 1, 20)
    assert len(reponse["resultats"]) == 6
    assert set(reponse) == {"total", "page", "taille", "resultats", "filtres", "depuis_cache"}


def test_une_carte_a_exactement_les_champs_du_contrat(client):
    reponse = chercher(client, q="gratin")
    assert reponse["resultats"] == [{
        "id": "22983",
        "titre": "Gratin de Courgettes à la viande",
        "image": "https://assets.afcdn.com/recipe/20221013/136095_w1024h1024c1cx3072cy1728cxt0cyt0cxb6144cyb3456.jpg",
        "categorie": "Plat principal",
        "type_plat": "gratin de légumes",
        "note": 4.8,
        "nb_avis": 258,
        "temps_total": 120,
        "difficulte": "Facile",
    }]


# --- Le texte cherché ---

def test_q_vide_renvoie_tout(client):
    assert chercher(client, q="  ")["total"] == 6


def test_q_trouve_malgre_pluriel_et_majuscules(client):
    assert set(ids(chercher(client, q="COURGETTE"))) == {VELOUTE, TIMBALES, GRATIN}


def test_q_cherche_dans_les_tags(client):
    assert set(ids(chercher(client, q="gruyère"))) == {GRATIN}          # seulement dans ses tags


def test_q_cherche_dans_le_type_de_plat(client):
    assert set(ids(chercher(client, q="soupe"))) >= {VELOUTE}           # "soupe" n'est pas dans son titre


def test_tous_les_mots_doivent_etre_presents_mais_pas_dans_le_meme_champ(client):
    # "timbales" est dans le titre, "menthe" dans les tags
    assert ids(chercher(client, q="timbales menthe")) == [TIMBALES]
    assert chercher(client, q="timbales chocolat")["total"] == 0


def test_q_ignore_les_etapes(client):
    """Sinon "cocotte" ou "four" ramèneraient des recettes sans rapport."""
    assert chercher(client, q="cocotte")["total"] == 0


def test_pertinence_le_titre_compte_plus(client):
    # Le thon est dans le titre de la tarte au thon ; "tarte" est dans le titre des deux tartes
    assert ids(chercher(client, q="tarte citron"))[0] == TARTE_CITRON
    # Oeuf : jamais dans un titre. Courgette : dans le titre du gratin et du velouté
    assert set(ids(chercher(client, q="courgette"))[:2]) <= {VELOUTE, GRATIN, TIMBALES}


# --- Les filtres ---

def test_plusieurs_valeurs_d_un_meme_filtre_ou(client):
    reponse = chercher(client, type_plat=["soupe", "tarte au thon"])
    assert set(ids(reponse)) == {VELOUTE, TARTE_THON}


def test_des_filtres_differents_et(client):
    reponse = chercher(client, categorie="Entrée", temps_max=30)
    assert set(ids(reponse)) == {VELOUTE, TIMBALES}


@pytest.mark.parametrize("filtre, valeur, attendus", [
    ("categorie", "Dessert", {TARTE_CITRON}),
    ("difficulte", "Facile", {GRATIN}),                  # et pas "Très facile"
    ("cout", "Moyen", {GRATIN}),
])
def test_chaque_filtre_compare_la_valeur_exacte(client, filtre, valeur, attendus):
    reponse = chercher(client, **{filtre: valeur})
    assert set(ids(reponse)) == attendus
    assert reponse["total"] == len(attendus)


def test_un_filtre_vide_est_ignore(client):
    assert chercher(client, categorie="")["total"] == 6


def test_note_min_est_comprise(client):
    assert set(ids(chercher(client, note_min=4.8))) == {VELOUTE, TARTE_THON, TIMBALES, GRATIN}


def test_temps_max_est_compris(client):
    assert set(ids(chercher(client, temps_max=25))) == {VELOUTE, TIMBALES}


# --- Les compteurs ---

def test_compteurs_sans_filtre(client):
    filtres = chercher(client)["filtres"]
    assert list(filtres["categorie"].items()) == [("Entrée", 3), ("Dessert", 1), ("Plat principal", 1)]
    assert filtres["difficulte"] == {"Très facile": 4, "Facile": 1}
    assert filtres["cout"] == {"Bon marché": 4, "Moyen": 1}
    assert len(filtres["type_plat"]) == 5


def test_un_compteur_ignore_son_propre_filtre_mais_pas_les_autres(client):
    filtres = chercher(client, difficulte="Facile")["filtres"]
    assert filtres["difficulte"] == {"Très facile": 4, "Facile": 1}      # inchangé : on peut en cocher une 2e
    assert filtres["categorie"] == {"Plat principal": 1}                 # tient compte de "Facile"


def test_compteurs_tiennent_compte_du_texte_de_la_note_et_du_temps(client):
    assert chercher(client, q="courgette")["filtres"]["categorie"] == {"Entrée": 2, "Plat principal": 1}
    assert chercher(client, note_min=4.9)["filtres"]["categorie"] == {"Entrée": 1}
    assert chercher(client, temps_max=20)["filtres"]["categorie"] == {"Entrée": 1}


# --- Le tri. La recette sans note ni temps (MYSTERE) est toujours à la fin. ---

@pytest.mark.parametrize("tri, attendus", [
    ("note_desc", [VELOUTE, TIMBALES, TARTE_THON, GRATIN, TARTE_CITRON, MYSTERE]),   # égalité à 4.8 : plus d'avis d'abord
    ("note_asc", [TARTE_CITRON, TIMBALES, TARTE_THON, GRATIN, VELOUTE, MYSTERE]),
    ("temps_asc", [TIMBALES, VELOUTE, TARTE_CITRON, TARTE_THON, GRATIN, MYSTERE]),
    ("temps_desc", [GRATIN, TARTE_CITRON, TARTE_THON, VELOUTE, TIMBALES, MYSTERE]),
    ("avis_desc", [TARTE_CITRON, TIMBALES, TARTE_THON, GRATIN, VELOUTE, MYSTERE]),
    ("date_desc", [TARTE_CITRON, TARTE_THON, GRATIN, VELOUTE, TIMBALES, MYSTERE]),
])
def test_tris(client, tri, attendus):
    assert ids(chercher(client, tri=tri)) == attendus


# --- Les pages ---

def test_les_pages_se_suivent_sans_trou_ni_doublon(client):
    pages = [chercher(client, page=n, taille=2) for n in (1, 2, 3, 4)]
    assert [len(p["resultats"]) for p in pages] == [2, 2, 2, 0]
    assert len({i for p in pages for i in ids(p)}) == 6
    assert all(p["total"] == 6 for p in pages)
    assert (pages[1]["page"], pages[1]["taille"]) == (2, 2)


# --- Les demandes incorrectes ---

@pytest.mark.parametrize("parametres", [
    {"tri": "date_asc"}, {"page": 0}, {"taille": 0}, {"taille": 101}, {"note_min": "bonne"}, {"temps_max": -1},
    {"page": 501, "taille": 20},                         # au-delà de la 10 000e recette
])
def test_parametre_incorrect_422(client, parametres):
    assert client.get("/recherche", params=parametres).status_code == 422


# --- Le cache ---

def test_la_2e_recherche_vient_du_cache(client):
    premiere, seconde = chercher(client, q="tarte"), chercher(client, q="tarte")
    assert (premiere["depuis_cache"], seconde["depuis_cache"]) == (False, True)
    assert seconde | {"depuis_cache": False} == premiere


def test_l_ordre_des_parametres_ne_change_rien(client):
    client.get("/recherche?q=tarte&cout=Moyen&cout=Bon marché")
    assert client.get("/recherche?cout=Bon marché&cout=Moyen&q=tarte").json()["depuis_cache"] is True


def test_deux_recherches_differentes_ne_se_melangent_pas(client):
    chercher(client, q="tarte")
    assert chercher(client, q="tarte", page=2)["depuis_cache"] is False
    assert chercher(client, q="courgette")["depuis_cache"] is False


def test_le_cache_dure_10_minutes(client, faux_redis):
    chercher(client, q="tarte")
    [cle] = faux_redis.keys("recherche:*")
    assert 590 <= faux_redis.ttl(cle) <= 600


def test_une_recherche_sans_resultat_n_est_pas_gardee(client):
    """Sinon, une recherche faite avant l'arrivée des recettes resterait vide 10 minutes."""
    chercher(client, q="introuvable")
    assert chercher(client, q="introuvable")["depuis_cache"] is False


def test_index_de_test_a_part():
    assert INDEX_TEST != "recettes"
