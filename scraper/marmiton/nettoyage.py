"""Nettoyage d'une recette brute (telle que le spider la renvoie) en recette propre.

Une petite fonction par champ, puis `nettoyer()` qui les appelle toutes.
Le format de la recette propre est décrit dans docs/contrats.md.

Essayer sur un fichier du spider (depuis le dossier scraper/) :
  python -m marmiton.nettoyage test1.json
"""
import json
import re
import sys
from datetime import datetime, timezone

# Valeurs possibles sur Marmiton (servent à repérer difficulté et coût dans les mots-clés)
DIFFICULTES = ["Très facile", "Facile", "Moyenne", "Difficile"]
COUTS = ["Bon marché", "Moyen", "Assez cher"]

SUFFIXE_TITRE = re.compile(r"\s*:\s*la meilleure recette\s*$", re.IGNORECASE)
# Durée au format ISO 8601 : "PT1H25M" = 1 heure 25 minutes, "P1DT2H" = 1 jour 2 heures
DUREE_ISO = re.compile(r"^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:\d+S)?)?$")


def texte_propre(texte):
    """'  Préchauffer\\r\\n le four. ' -> 'Préchauffer le four.' (None si vide).

    - remplace les retours à la ligne et espaces multiples par un seul espace
    - enlève la ponctuation orpheline au début (", fermer la cocotte" -> "fermer la cocotte")
    """
    if not isinstance(texte, str):
        return None
    texte = re.sub(r"\s+", " ", texte).strip()
    texte = texte.lstrip(",;. ").strip()
    return texte or None


def liste_propre(elements):
    """Nettoie chaque texte d'une liste et enlève les éléments vides."""
    if not isinstance(elements, list):
        return []
    propres = (texte_propre(e) for e in elements)
    return [e for e in propres if e]


def nettoyer_titre(titre):
    """'Tarte aux pommes : la meilleure recette' -> 'Tarte aux pommes' ; 1re lettre en majuscule."""
    titre = texte_propre(titre)
    if titre is None:
        return None
    titre = SUFFIXE_TITRE.sub("", titre)
    if not titre:
        return None
    # 'gratin de ravioles' -> 'Gratin de ravioles' (on ne touche qu'à la 1re lettre)
    return titre[0].upper() + titre[1:]


def duree_en_minutes(duree):
    """'PT1H25M' -> 85, 'PT50M' -> 50, 'P1DT2H' -> 1560. None si absent ou illisible."""
    if not isinstance(duree, str):
        return None
    match = DUREE_ISO.match(duree.strip())
    if not match:
        return None
    jours, heures, minutes = (int(x) if x else 0 for x in match.groups())
    return jours * 24 * 60 + heures * 60 + minutes


def nombre_portions(portions):
    """'4 personnes' -> 4, '6' -> 6. None si aucun nombre."""
    if isinstance(portions, int):
        return portions
    if not isinstance(portions, str):
        return None
    match = re.search(r"\d+", portions)
    return int(match.group()) if match else None


def en_nombre(valeur, type_voulu):
    """Convertit en float/int si possible ('4.8' -> 4.8), sinon None."""
    try:
        return type_voulu(valeur)
    except (TypeError, ValueError):
        return None


def valeur_connue(texte, valeurs):
    """Renvoie la valeur de la liste qui correspond au texte (sans tenir compte des majuscules)."""
    if not texte:
        return None
    for valeur in valeurs:
        if texte.strip().lower() == valeur.lower():
            return valeur
    return None


def decouper_mots_cles(mots_cles, titre):
    """Découpe le champ 'keywords' de Marmiton en (type_plat, tags).

    Format : "<titre>, <type de plat>, <ingrédient>, ..., <difficulté>, <coût>"
    Le titre peut contenir des virgules : on l'enlève donc AVANT de couper aux virgules.
    Si le texte ne commence pas par le titre (format changé), on ne devine pas : (None, []).
    """
    mots_cles = texte_propre(mots_cles)
    if not mots_cles or not titre or not mots_cles.lower().startswith(titre.lower()):
        return None, []
    reste = mots_cles[len(titre):]
    morceaux = [m.strip() for m in reste.split(",") if m.strip()]
    # difficulté et coût ont déjà leur propre champ : on les retire
    morceaux = [m for m in morceaux
                if not valeur_connue(m, DIFFICULTES) and not valeur_connue(m, COUTS)]
    if not morceaux:
        return None, []
    # type de plat en minuscules : "Tarte à la frangipane" et "tarte à la frangipane" = même filtre
    return morceaux[0].lower(), morceaux[1:]


def chercher_dans_mots_cles(mots_cles, valeurs):
    """Roue de secours : trouve une valeur connue (ex. 'Facile') parmi les mots-clés."""
    for morceau in (mots_cles or "").split(","):
        trouve = valeur_connue(morceau, valeurs)
        if trouve:
            return trouve
    return None


def nettoyer(brute, maintenant=None):
    """Transforme une recette brute (dict du spider) en recette propre (voir docs/contrats.md)."""
    titre = nettoyer_titre(brute.get("titre"))
    mots_cles = brute.get("mots_cles")
    type_plat, tags = decouper_mots_cles(mots_cles, titre)
    maintenant = maintenant or datetime.now(timezone.utc)

    return {
        "id": brute.get("id"),
        "url": brute.get("url"),
        "titre": titre,
        "categorie": texte_propre(brute.get("categorie")),
        "type_plat": type_plat,
        "temps_preparation": duree_en_minutes(brute.get("temps_preparation")),
        "temps_cuisson": duree_en_minutes(brute.get("temps_cuisson")),
        "temps_total": duree_en_minutes(brute.get("temps_total")),
        "portions": nombre_portions(brute.get("portions")),
        "ingredients": liste_propre(brute.get("ingredients")),
        "etapes": liste_propre(brute.get("etapes")),
        "tags": tags,
        "note": en_nombre(brute.get("note"), float),
        "nb_avis": en_nombre(brute.get("nb_avis"), int),
        # CSS d'abord ; si vide (sélecteur cassé ?), roue de secours dans les mots-clés
        "difficulte": (valeur_connue(brute.get("difficulte"), DIFFICULTES)
                       or chercher_dans_mots_cles(mots_cles, DIFFICULTES)),
        "cout": (valeur_connue(brute.get("cout"), COUTS)
                 or chercher_dans_mots_cles(mots_cles, COUTS)),
        "auteur": texte_propre(brute.get("auteur")),
        "image": brute.get("image"),
        # ATTENTION : beaucoup de recettes ont 2006-10-23 (date de migration du site, pas fiable)
        "date_publication": brute.get("date_publication"),
        "date_scraping": maintenant.isoformat(timespec="seconds"),
    }


if __name__ == "__main__":
    # python -m marmiton.nettoyage test1.json  -> affiche les recettes nettoyées
    with open(sys.argv[1], encoding="utf-8") as fichier:
        recettes = json.load(fichier)
    print(json.dumps([nettoyer(r) for r in recettes], ensure_ascii=False, indent=2))
