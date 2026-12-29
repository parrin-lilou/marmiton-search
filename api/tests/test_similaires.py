"""GET /recettes/{id}/similaires (étape 7), avec un vrai Elasticsearch."""
import pytest

from tests.conftest import GRATIN, MYSTERE, TARTE_CITRON, TARTE_THON, TIMBALES, VELOUTE
from tests.test_recherche import ids


def similaires(client, id, **parametres):
    reponse = client.get(f"/recettes/{id}/similaires", params=parametres)
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


def test_trouve_les_recettes_qui_se_ressemblent(client):
    trouvees = ids(similaires(client, GRATIN))
    assert {VELOUTE, TIMBALES} <= set(trouvees)              # les deux autres à la courgette


def test_la_plus_proche_d_abord(client):
    assert ids(similaires(client, TARTE_THON))[0] == TARTE_CITRON


def test_jamais_la_recette_elle_meme(client):
    for id in (GRATIN, VELOUTE, TIMBALES, TARTE_THON, TARTE_CITRON):
        assert id not in ids(similaires(client, id))


def test_memes_champs_que_les_cartes_de_la_recherche(client):
    reponse = similaires(client, GRATIN)
    assert set(reponse) == {"resultats"}
    cartes = {r["id"]: r for r in client.get("/recherche").json()["resultats"]}
    assert reponse["resultats"]
    for carte in reponse["resultats"]:
        assert carte == cartes[carte["id"]]


def test_taille(client):
    assert len(similaires(client, GRATIN, taille=1)["resultats"]) == 1


@pytest.mark.parametrize("taille", [0, 21])
def test_taille_incorrecte_422(client, taille):
    assert client.get(f"/recettes/{GRATIN}/similaires", params={"taille": taille}).status_code == 422


def test_rien_de_proche_donne_une_liste_vide(client):
    assert similaires(client, MYSTERE) == {"resultats": []}


def test_id_inconnu_404(client):
    reponse = client.get("/recettes/123456789/similaires")
    assert reponse.status_code == 404
    assert "123456789" in reponse.json()["detail"]
