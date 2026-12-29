# Étape 6a : la page de recherche (barre, cartes, pages)

## Le but
Les étapes 1 à 5 ont tout préparé : les recettes sont dans Mongo, cherchables dans Elasticsearch,
et l'API (port 8000) répond en JSON. Il manque **ce que voit l'utilisateur** : une page web.
```
Navigateur (la page, port 8080) ──"/recherche?q=courgette"──> API (port 8000) ──> Elasticsearch
                                <──────────── JSON ───────────
```
La page **ne contient aucune recette** : à chaque recherche, elle demande à l'API, reçoit du JSON
et le transforme en cartes.

L'étape 6 est découpée en 3 : **6a** la page de base (ici), **6b** les filtres et le tri,
**6c** la fiche d'une recette.

## Les 3 langages d'une page web (dossier `interface/`)
| Fichier | Langage | Rôle | Analogie |
| --- | --- | --- | --- |
| `index.html` | HTML | la structure : en-tête, barre de recherche, zones vides à remplir | le squelette |
| `style.css` | CSS | l'apparence : couleurs, grille de 3 cartes, boutons | les vêtements |
| `app.js` | JavaScript | l'action : appeler l'API, fabriquer les cartes | les muscles |

On n'utilise **pas de framework** (React, Vue…) : 3 fichiers simples suffisent et se lisent facilement.

## Ce qui se passe quand on cherche « courgette »
1. On tape « courgette » puis Entrée : `app.js` lit le texte (fonction `chercher`).
2. Il appelle l'API avec `fetch` : `localhost:8000/recherche?q=courgette&page=1&taille=12&tri=pertinence`.
3. L'API répond en JSON : `total` (57) et `resultats` (les 12 recettes de cette page).
4. Pour chaque recette, `fabriquerCarte` crée une carte : photo, titre,
   ligne 1 **★ note (avis) · ⏱ temps**, ligne 2 **difficulté** (comme sur la maquette).
5. `afficherPages` calcule le nombre de pages : 57 ÷ 12 = 4,75, donc **5 pages**.
6. Un clic sur « 2 » refait la même chose avec `page=2`.

À l'ouverture, sans texte, la page montre **toutes** les recettes, les mieux notées d'abord
(`tri=note_desc`), pour ne jamais être vide.

**Les cas prévus :**
| Cas | Ce qu'on affiche |
| --- | --- |
| aucun résultat | « Aucune recette trouvée pour « corgette ». Essaie un autre mot. » |
| API éteinte | « Le serveur ne répond pas… » (au lieu d'une page blanche) |
| pas de photo, ou photo cassée | un rectangle gris |
| pas de note ou pas de temps | la partie manquante n'est pas affichée |

## Dans Docker
Un 6e service, `interface` : une boîte **nginx** (un petit serveur web) qui envoie les 3 fichiers
au navigateur. Dans la boîte, nginx écoute sur le port 80 ; `"8080:80"` le rend accessible sur
**http://localhost:8080**.

## Les questions possibles à l'oral
- **« Pourquoi la page appelle `localhost:8000` et pas `api:8000` ? »** Les noms de services
  (`api`, `mongo`…) n'existent qu'**à l'intérieur** de Docker. Le JavaScript, lui, tourne dans le
  **navigateur** de l'utilisateur, hors de Docker : il passe donc par le port ouvert sur l'ordinateur.
- **« La page est sur le port 8080, l'API sur 8000 : le navigateur ne bloque pas ? »** Si, par
  défaut. Mais l'API autorise ces appels grâce au **CORS** (ajouté par Camille à l'étape 5).
- **« Pourquoi nginx et pas Python ? »** Il n'y a rien à calculer côté serveur : juste 3 fichiers à
  envoyer. nginx est fait pour ça, très léger et rapide.
- **« Pourquoi `textContent` et pas `innerHTML` ? »** Par sécurité : si un titre de recette contenait
  du code (`<script>…`), il s'afficherait comme du texte au lieu de s'exécuter dans la page.
- **« Pourquoi 12 par page ? »** 4 lignes de 3 cartes. C'est l'interface qui choisit (`taille=12`).

## À faire sur ton ordinateur
Avec Docker Desktop ouvert, dans `~/Desktop/marmiton-search` :
```bash
git fetch origin && git checkout etape-6a-interface && git pull
docker compose up -d --build interface     # construit la page et lance aussi l'API, ES, Redis, Mongo
```
Puis ouvre **http://localhost:8080** et vérifie :
1. à l'ouverture : « 1336 recettes », 12 cartes, les mieux notées d'abord, des boutons de page ;
2. tape « courgette » + Entrée : environ 57 recettes, 5 pages ;
3. clique sur « 2 », puis « Suivant » ;
4. tape « hippopotame » : le message « Aucune recette trouvée » (depuis l’étape 7, « corgette » trouve les courgettes) ;
5. `docker compose stop api`, puis cherche : le message « Le serveur ne répond pas » ;
   ensuite `docker compose start api`.

Après une modification de `index.html`, `style.css` ou `app.js` : relancer
`docker compose up -d --build interface`, puis recharger la page (Cmd + Maj + R).
