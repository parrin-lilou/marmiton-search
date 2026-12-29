"""La forme des réponses de l'API, recopiée de docs/contrats.md.

FastAPI s'en sert pour vérifier ce qu'on renvoie et pour écrire la documentation (/docs).
"int | None" = un entier, ou null si Marmiton ne donnait pas l'information.
"""
from pydantic import BaseModel


class Carte(BaseModel):
    """La version courte d'une recette, pour la page de résultats."""
    id: str
    titre: str
    image: str | None = None
    categorie: str | None = None
    type_plat: str | None = None
    note: float | None = None
    nb_avis: int | None = None
    temps_total: int | None = None
    difficulte: str | None = None


class Compteurs(BaseModel):
    """Pour chaque filtre : {valeur: nombre de recettes}, de la plus fréquente à la moins fréquente."""
    categorie: dict[str, int]
    type_plat: dict[str, int]
    difficulte: dict[str, int]
    cout: dict[str, int]


class PageDeResultats(BaseModel):
    total: int
    page: int
    taille: int
    resultats: list[Carte]
    filtres: Compteurs
    depuis_cache: bool
    approximatif: bool = False       # étape 7 : True = un mot n'existait pas, on a cherché les mots proches


class RecettesSimilaires(BaseModel):
    """Étape 7 : de la plus proche à la moins proche."""
    resultats: list[Carte]


class Recette(BaseModel):
    """La fiche complète."""
    id: str
    url: str
    titre: str
    categorie: str | None = None
    type_plat: str | None = None
    temps_preparation: int | None = None
    temps_cuisson: int | None = None
    temps_total: int | None = None
    portions: int | None = None
    ingredients: list[str] = []
    etapes: list[str] = []
    tags: list[str] = []
    note: float | None = None
    nb_avis: int | None = None
    difficulte: str | None = None
    cout: str | None = None
    auteur: str | None = None
    image: str | None = None
    date_publication: str | None = None


class Erreur(BaseModel):
    detail: str
