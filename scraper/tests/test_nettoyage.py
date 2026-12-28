"""Tests du nettoyage, sur 5 vraies recettes brutes récupérées par le spider (tests/donnees/)."""
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from marmiton.nettoyage import (decouper_mots_cles, duree_en_minutes, nettoyer,
                                nettoyer_titre, nombre_portions, texte_propre)

BRUTES = json.loads((Path(__file__).parent / "donnees" / "recettes_brutes.json").read_text(encoding="utf-8"))
PAR_ID = {r["id"]: r for r in BRUTES}
MAINTENANT = datetime(2026, 12, 28, 12, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize("brut, attendu", [
    ("PT50M", 50), ("PT1H25M", 85), ("PT2H", 120), ("PT0M", 0), ("P1DT2H", 1560),
    (None, None), ("", None), ("50 minutes", None),
])
def test_duree_en_minutes(brut, attendu):
    assert duree_en_minutes(brut) == attendu


@pytest.mark.parametrize("brut, attendu", [
    ("4 personnes", 4), ("6", 6), ("12 pièces", 12), ("quelques-uns", None), (None, None),
])
def test_nombre_portions(brut, attendu):
    assert nombre_portions(brut) == attendu


def test_titre_sans_suffixe():
    assert nettoyer_titre("Tarte aux pommes : la meilleure recette") == "Tarte aux pommes"
    assert nettoyer_titre("Tarte aux pommes") == "Tarte aux pommes"   # rien à enlever
    assert nettoyer_titre(None) is None


def test_texte_propre():
    assert texte_propre("  Préchauffer\r\n\r\n le four.  ") == "Préchauffer le four."
    assert texte_propre(", fermer la cocotte. ") == "fermer la cocotte."
    assert texte_propre("   ") is None


def test_etapes_sales_nettoyees():
    etapes = nettoyer(PAR_ID["21369"], MAINTENANT)["etapes"]     # velouté de courgettes
    assert etapes[2] == "fermer la cocotte, démarrer la cuisson."
    assert all(e == e.strip() and "  " not in e for e in etapes)


def test_retours_a_la_ligne_supprimes():
    etapes = nettoyer(PAR_ID["22082"], MAINTENANT)["etapes"]     # tarte au citron
    assert "\r" not in etapes[0] and "\n" not in etapes[0]


def test_type_plat_et_tags():
    recette = nettoyer(PAR_ID["21369"], MAINTENANT)
    assert recette["type_plat"] == "soupe"
    assert recette["tags"] == ["courgette", "Vache qui rit®", "bouillon"]


def test_titre_avec_virgules():
    """Le piège : 'Tarte thon, tomate et moutarde' contient des virgules."""
    recette = nettoyer(PAR_ID["17226"], MAINTENANT)
    assert recette["titre"] == "Tarte thon, tomate et moutarde"
    assert recette["type_plat"] == "tarte au thon"
    assert "Très facile" not in recette["tags"] and "Bon marché" not in recette["tags"]


def test_mot_apres_le_cout_garde():
    """'..., Très facile, Bon marché, rapide' : on retire difficulté et coût, on garde 'rapide'."""
    recette = nettoyer(PAR_ID["21864"], MAINTENANT)
    assert recette["tags"][-1] == "rapide"


def test_type_plat_en_minuscules():
    assert decouper_mots_cles("Tarte poires, Tarte à la frangipane, poire", "Tarte poires") == (
        "tarte à la frangipane", ["poire"])


def test_format_mots_cles_change():
    """Si les mots-clés ne commencent plus par le titre, on ne devine pas."""
    assert decouper_mots_cles("soupe, courgette", "Velouté de courgettes") == (None, [])


def test_roue_de_secours_difficulte_et_cout():
    """Sélecteurs CSS cassés (None) : on retrouve les valeurs dans les mots-clés."""
    brute = dict(PAR_ID["22983"], difficulte=None, cout=None)
    recette = nettoyer(brute, MAINTENANT)
    assert recette["difficulte"] == "Facile" and recette["cout"] == "Moyen"


def test_recette_complete():
    recette = nettoyer(PAR_ID["22983"], MAINTENANT)              # gratin de courgettes
    assert recette == {
        "id": "22983",
        "url": "https://www.marmiton.org/recettes/recette_gratin-de-courgettes_22983.aspx",
        "titre": "Gratin de Courgettes à la viande",
        "categorie": "Plat principal",
        "type_plat": "gratin de légumes",
        "temps_preparation": 60, "temps_cuisson": 60, "temps_total": 120,
        "portions": 6,
        "ingredients": ["6 courgettes de taille moyenne", "1 oignon"],
        "etapes": ["1) Couper la moitié de l'oignon en lamelles et les courgettes en rondelles."],
        "tags": ["courgette", "oignon", "viande hachée", "coulis de tomate",
                 "crème fraîche liquide", "gruyère râpé", "poivre", "sel"],
        "note": 4.8, "nb_avis": 258,
        "difficulte": "Facile", "cout": "Moyen",
        "auteur": "Anonyme",
        "image": "https://assets.afcdn.com/recipe/20221013/136095_w1024h1024c1cx3072cy1728cxt0cyt0cxb6144cyb3456.jpg",
        "date_publication": "2006-10-23T11:43:00+02:00",
        "date_scraping": "2026-12-28T12:00:00+00:00",
    }


def test_toutes_les_recettes_ont_un_type_de_plat():
    for brute in BRUTES:
        assert nettoyer(brute, MAINTENANT)["type_plat"], brute["titre"]


def test_titre_premiere_lettre_en_majuscule():
    assert nettoyer_titre("gratin de ravioles et courgettes") == "Gratin de ravioles et courgettes"
    # on ne touche qu'à la 1re lettre : le reste est gardé tel quel
    assert nettoyer_titre("Tian de Courgettes et de Tomates") == "Tian de Courgettes et de Tomates"
    assert nettoyer_titre("'The' tarte aux fraises") == "'The' tarte aux fraises"
