"""GET /recettes/{id} (vrai Elasticsearch)."""
from tests.conftest import PRESQUE_VIDE, PROPRES


def test_fiche_complete_sans_date_scraping(client):
    reponse = client.get("/recettes/22983")
    attendue = next(r for r in PROPRES if r["id"] == "22983")
    assert reponse.status_code == 200
    assert reponse.json() == {champ: v for champ, v in attendue.items() if champ != "date_scraping"}


def test_fiche_avec_des_champs_vides(client):
    fiche = client.get("/recettes/999").json()
    assert fiche == {champ: v for champ, v in PRESQUE_VIDE.items() if champ != "date_scraping"}


def test_id_inconnu_404(client):
    reponse = client.get("/recettes/123456789")
    assert reponse.status_code == 404
    assert "123456789" in reponse.json()["detail"]
