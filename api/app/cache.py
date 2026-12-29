"""Le cache : garde dans Redis les réponses des recherches récentes, pendant 10 minutes.

Si deux personnes cherchent "courgette", la 2e réponse sort directement de Redis,
sans redemander à Elasticsearch.
"""
import json
import logging
from urllib.parse import urlencode

import redis

DUREE_SECONDES = 10 * 60

journal = logging.getLogger("uvicorn.error")       # le journal affiché par "docker compose logs api"


def cle_de_cache(parametres):
    """Le nom de la réponse dans Redis : l'adresse de la recherche, paramètres TRIÉS.

    Ainsi ?a=1&b=2 et ?b=2&a=1 donnent la même clé, donc la même réponse gardée.
    """
    paires = []
    for nom, valeur in parametres.items():
        valeurs = valeur if isinstance(valeur, list) else [valeur]
        paires += [(nom, str(v)) for v in valeurs if v is not None]
    return "recherche:" + urlencode(sorted(paires))


class CacheRecherches:
    """Si Redis est éteint, on fait comme si le cache était vide : c'est plus lent, mais ça marche."""

    def __init__(self, client_redis):
        self.redis = client_redis

    def lire(self, cle):
        """Renvoie la réponse gardée, ou None s'il n'y en a pas."""
        try:
            texte = self.redis.get(cle)
        except redis.RedisError as erreur:
            journal.warning("Redis ne répond pas, recherche sans cache : %s", erreur)
            return None
        return json.loads(texte) if texte else None

    def garder(self, cle, reponse):
        try:
            # ex = durée de vie : Redis efface la clé tout seul au bout de ce temps
            self.redis.set(cle, json.dumps(reponse, ensure_ascii=False), ex=DUREE_SECONDES)
        except redis.RedisError as erreur:
            journal.warning("Redis ne répond pas, réponse non gardée : %s", erreur)
