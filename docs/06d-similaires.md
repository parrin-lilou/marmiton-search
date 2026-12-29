# Étape 6d : afficher la recherche avancée (fautes de frappe, recettes similaires)

## Le but
L'étape 7 (Camille) a ajouté deux fonctions dans l'API. Cette étape les **montre** dans l'interface.

## 1. Le message « faute corrigée »
Quand l'API répond `"approximatif": true` (un mot tapé n'existe dans aucune recette, et elle a cherché
les mots proches), la ligne au-dessus des cartes devient :

> Aucune recette avec « corgette ». Voici les plus proches : 90 recettes

Une recherche bien écrite ne change pas.

## 2. Les recettes similaires, sous la fiche
1. La fiche s'affiche d'abord, comme avant.
2. **Ensuite**, la page appelle la 3e adresse de l'API : `/recettes/{id}/similaires?taille=4`.
   Deux appels séparés : la fiche n'attend pas les similaires.
3. On affiche les recettes avec **la même fonction que la liste** (`fabriquerCarte`) : c'est pour ça que
   Camille renvoie exactement les mêmes champs qu'une carte.
4. Liste vide ou erreur : le bloc n'apparaît pas. C'est un bonus, il ne doit jamais casser la fiche.

## 3. Le bouton « ← Retour aux résultats »
Avant, il faisait « page précédente ». Mais depuis une recette similaire, la page précédente, c'est
**une autre fiche**. Maintenant :

| Bouton | Ce qu'il fait |
| --- | --- |
| « ← Retour aux résultats » | revient **toujours à la liste** (mêmes filtres, même page) |
| Précédent du navigateur | recule d'**une fiche à la fois** |

**Comment ?** Chaque fiche a une **profondeur** : 1 = ouverte depuis la liste, 2 = une similaire de
celle-ci, etc. Elle est rangée dans l'historique du navigateur (`history.state`). « Retour » recule
d'autant de pas : `history.go(-profondeur)`. Une fiche ouverte par un lien copié a la profondeur 0 :
« Retour » va alors simplement à la liste.

## Les questions possibles à l'oral
- **« Comment l'interface sait qu'une faute a été corrigée ? »** L'API le dit avec `approximatif` ;
  l'interface ne fait qu'afficher le message.
- **« Pourquoi deux appels pour une fiche ? »** La fiche s'affiche tout de suite ; les similaires
  arrivent juste après. Si elles échouent, la fiche reste lisible.
- **« Pourquoi réutiliser les mêmes cartes ? »** Un seul code pour la liste et les similaires : grâce au
  contrat (`docs/contrats.md`), les deux adresses renvoient les mêmes champs.

## À faire sur ton ordinateur
Dans `~/Desktop/marmiton-search` (l'API de l'étape 7 doit être reconstruite aussi) :
```bash
git fetch origin && git checkout etape-6d-similaires && git pull
docker compose up -d --build api interface
```
Puis http://localhost:8080 (Cmd + Maj + R) et essaie :
1. cherche « corgette » : le message « Aucune recette avec « corgette ». Voici les plus proches » ;
2. cherche « courgette », va en page 2, ouvre une fiche : 4 recettes similaires en bas ;
3. clique sur une similaire, puis encore une : « ← Retour aux résultats » revient à la page 2 ;
4. rouvre une fiche, une similaire, puis le bouton **Précédent** : on revient à la fiche d'avant.
