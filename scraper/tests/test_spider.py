"""Tests du spider sur des pages Marmiton enregistrées : pas besoin d'internet.

Lancer depuis le dossier scraper/ :  python -m pytest -q
"""
from pathlib import Path

import pytest
from scrapy.http import HtmlResponse, Request
from scrapy.utils.test import get_crawler

from marmiton.spiders.recettes import RecettesSpider, extraire_id

PAGES = Path(__file__).parent / "pages"
URL_LISTE = "https://www.marmiton.org/recettes/recherche.aspx?aqt=courgette&page=2"
URL_RECETTE = "https://www.marmiton.org/recettes/recette_courgette-farcie_11173.aspx"


def fausse_reponse(url, html, status=200):
    """Fabrique une réponse Scrapy à partir d'un fichier HTML, comme si on l'avait téléchargé."""
    return HtmlResponse(url=url, body=html.encode("utf-8"), encoding="utf-8",
                        status=status, request=Request(url))


@pytest.fixture
def spider():
    crawler = get_crawler(RecettesSpider)
    crawler.stats.open_spider()
    return RecettesSpider.from_crawler(crawler, max_pages=3)


def test_page_resultats_donne_15_recettes_et_la_page_suivante(spider):
    html = (PAGES / "liste.html").read_text(encoding="utf-8")
    requetes = list(spider.parse_resultats(fausse_reponse(URL_LISTE, html), mot="courgette", page=2))
    recettes = [r.url for r in requetes if "/recette_" in r.url]
    assert len(recettes) == 15                      # pas les 5 liens du pied de page
    assert not any("tiramisu" in u for u in recettes)
    assert requetes[-1].url.endswith("aqt=courgette&page=3")  # page suivante


def test_pagination_s_arrete_a_max_pages(spider):
    html = (PAGES / "liste.html").read_text(encoding="utf-8")
    requetes = list(spider.parse_resultats(fausse_reponse(URL_LISTE, html), mot="courgette", page=3))
    assert not any("page=4" in r.url for r in requetes)


def test_fiche_recette(spider):
    html = (PAGES / "recette.html").read_text(encoding="utf-8")
    recette = next(spider.parse_recette(fausse_reponse(URL_RECETTE, html)))
    assert recette["id"] == "11173"
    assert recette["titre"] == "Courgette farcie : la meilleure recette"
    assert recette["temps_total"] == "PT50M"
    assert recette["portions"] == "4 personnes"
    assert "250 g de boeuf haché" in recette["ingredients"]   # accents bien décodés
    assert len(recette["etapes"]) == 8
    assert recette["note"] == 4.8 and recette["nb_avis"] == 136
    assert recette["difficulte"] == "Moyenne" and recette["cout"] == "Moyen"


def test_changement_du_site_detecte(spider):
    """Si Marmiton supprime le JSON-LD ou renomme ses classes, on doit le voir."""
    html = (PAGES / "recette.html").read_text(encoding="utf-8").replace("application/ld+json", "text/plain")
    assert list(spider.parse_recette(fausse_reponse(URL_RECETTE, html))) == []
    assert spider.crawler.stats.get_value("alertes/json_ld_absent") == 1

    liste = (PAGES / "liste.html").read_text(encoding="utf-8").replace("search-list__item", "nouvelle-classe")
    list(spider.parse_resultats(fausse_reponse(URL_LISTE, liste), mot="courgette", page=1))
    assert spider.crawler.stats.get_value("alertes/page_resultats_vide") == 1


def test_404_compte(spider):
    assert list(spider.parse_recette(fausse_reponse(URL_RECETTE, "", status=404))) == []
    assert spider.crawler.stats.get_value("erreurs/404") == 1


def test_extraire_id():
    assert extraire_id(URL_RECETTE) == "11173"
    assert extraire_id("https://www.marmiton.org/autre-page") is None
