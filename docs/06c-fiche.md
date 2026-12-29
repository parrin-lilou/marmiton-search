# Étape 6c : la fiche d'une recette

## Le but
Les cartes ne montrent qu'un résumé. En 6c, **cliquer sur une carte ouvre la fiche complète** :
photo, catégorie, infos, ingrédients, étapes, auteur et lien vers Marmiton.

## Ce qui se passe quand on clique sur une carte
1. La carte est un **lien** vers `#recette/22983`. Cliquer change seulement la **fin de l'adresse**
   (après le `#`) : le navigateur ne recharge pas la page.
2. `app.js` remarque ce changement (événement `hashchange`, fonction `suivreAdresse`).
3. Il appelle **l'autre adresse de l'API** : `localhost:8000/recettes/22983`. Elle renvoie la recette
   **complète**, alors que `/recherche` ne renvoie que la version courte des cartes.
4. Il **cache** la liste (filtres + cartes) et **affiche** la fiche (`fabriquerFiche`).
5. « ← Retour aux résultats » fait l'inverse : la liste réapparaît **telle quelle**, avec les mêmes
   filtres, la même page et au même endroit. Pas besoin de refaire la recherche, elle était juste cachée.

## Pourquoi passer par l'adresse (`#recette/…`) ?
| Avantage | Exemple |
| --- | --- |
| le bouton **Précédent** du navigateur marche | on ouvre une fiche, « Précédent » → retour à la liste |
| on peut **partager** une recette | `localhost:8080/#recette/22082` ouvre directement la tarte au citron |

## La fiche
| Partie | Contenu |
| --- | --- |
| en haut | grande photo, « catégorie · type de plat », titre |
| ligne d'infos | temps total, personnes, ★ note (avis), « Difficulté : … », « Coût : … », date de publication |
| deux colonnes | **Ingrédients** (liste à puces), **Préparation** (liste numérotée) |
| en bas | « Recette proposée par … », « Voir la recette sur Marmiton ↗ » (nouvel onglet) |

Une info inconnue (`null`) n'est simplement pas affichée.

**Les tags ne sont pas affichés** : ce sont presque toujours les ingrédients principaux, donc un doublon
de la liste « Ingrédients ». Ils restent dans Elasticsearch, où ils servent à la recherche.

**La date de publication** n'est pas affichée quand c'est le **23/10/2006** : c'est la date de la
migration du site Marmiton, pas la vraie date (857 recettes sur 1 336 l'ont).

**Les cas prévus** : recette inconnue → « Cette recette n'existe pas » ; API éteinte → « Le serveur
ne répond pas » ; une recherche tapée pendant qu'une fiche est ouverte → retour à la liste.

## Les questions possibles à l'oral
- **« Pourquoi deux adresses dans l'API ? »** `/recherche` renvoie beaucoup de recettes en version
  **courte** (rapide à charger) ; `/recettes/{id}` renvoie **une** recette en version **complète**,
  seulement quand on l'ouvre.
- **« Qu'est-ce que le `#` dans l'adresse ? »** La partie après le `#` ne part pas au serveur : elle
  sert à la page elle-même. Changer cette partie ne recharge pas la page, mais crée une étape dans
  l'historique du navigateur.
- **« Pourquoi ne pas afficher la date 23/10/2006 ? »** C'est une fausse date (la migration du site),
  repérée en analysant les données à l'étape 3.

## À faire sur ton ordinateur
Dans `~/Desktop/marmiton-search` :
```bash
git fetch origin && git checkout etape-6c-fiche && git pull
docker compose up -d --build interface
```
Puis http://localhost:8080 (Cmd + Maj + R) et essaie :
1. coche un filtre, va en page 2, puis clique sur une carte : la fiche s'ouvre ;
2. « ← Retour aux résultats » : même filtre, même page ;
3. rouvre une fiche, puis le bouton **Précédent** du navigateur ;
4. copie l'adresse d'une fiche, ouvre-la dans un nouvel onglet ;
5. « Voir la recette sur Marmiton ↗ ».
