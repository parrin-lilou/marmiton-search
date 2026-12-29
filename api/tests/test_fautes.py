"""La tolérance aux fautes de frappe (étape 7), avec un vrai Elasticsearch."""
import pytest

from tests.conftest import GRATIN, TARTE_CITRON, TARTE_THON, TIMBALES, VELOUTE
from tests.test_recherche import chercher, ids


@pytest.mark.parametrize("faute", [
    "corgette",                 # lettre oubliée
    "courgettte",               # lettre en trop
    "couregtte",                # lettres inversées
    "coirgette",                # lettre remplacée
    "CORGETTES",
])
def test_une_faute_trouve_quand_meme(client, faute):
    reponse = chercher(client, q=faute)
    assert set(ids(reponse)) == {VELOUTE, TIMBALES, GRATIN}
    assert reponse["total"] == 3


def test_les_compteurs_et_les_filtres_marchent_avec_une_faute(client):
    assert chercher(client, q="corgette")["filtres"]["categorie"] == {"Entrée": 2, "Plat principal": 1}
    assert ids(chercher(client, q="corgette", difficulte="Facile")) == [GRATIN]


def test_approximatif_dit_si_on_a_corrige(client):
    assert chercher(client, q="corgette")["approximatif"] is True
    assert chercher(client, q="courgette")["approximatif"] is False
    assert chercher(client)["approximatif"] is False


def test_approximatif_est_garde_dans_le_cache(client):
    chercher(client, q="corgette")
    reponse = chercher(client, q="corgette")
    assert (reponse["depuis_cache"], reponse["approximatif"]) == (True, True)


def test_un_seul_mot_faux_parmi_plusieurs(client):
    assert ids(chercher(client, q="gratin de corgette")) == [GRATIN]     # "de" ne gêne pas
    assert ids(chercher(client, q="timbales mentge")) == [TIMBALES]      # l'un dans le titre, l'autre dans les tags


def test_tous_les_mots_restent_obligatoires(client):
    assert chercher(client, q="tarte corgette")["total"] == 0


def test_un_mot_bien_ecrit_n_est_jamais_remplace(client):
    """"thon" et "citron" existent, mais dans deux recettes différentes : on n'invente pas de résultat."""
    reponse = chercher(client, q="thon citron")
    assert (reponse["total"], reponse["approximatif"]) == (0, False)


def test_un_filtre_trop_strict_ne_declenche_pas_la_correction(client):
    reponse = chercher(client, q="courgette", categorie="Dessert")
    assert (reponse["total"], reponse["approximatif"]) == (0, False)


def test_un_mot_inconnu_ne_donne_toujours_rien(client):
    reponse = chercher(client, q="hippopotame")
    assert (reponse["total"], reponse["approximatif"]) == (0, False)


def test_les_mots_tres_courts_doivent_etre_exacts(client):
    assert chercher(client, q="sol")["total"] == 0           # sans cela, "sol" trouverait "sel"


def test_la_faute_marche_avec_un_tri(client):
    assert ids(chercher(client, q="tartte", tri="note_asc")) == [TARTE_CITRON, TARTE_THON]
