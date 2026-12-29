# Étape 6b : les filtres à gauche et le tri

## Le but
Après la 6a, on peut chercher avec des mots. Mais pour trouver « un dessert facile et pas cher en
moins de 30 minutes », taper des mots ne suffit pas : il faut des **filtres**. Ils s'appuient sur les
champs `keyword` d'Elasticsearch (étape 4) et sur les compteurs que renvoie l'API (étape 5).

## Ce qu'on voit
- **À gauche**, la colonne « Filtres » :
  - **Catégorie, Difficulté, Coût** : des cases à cocher, chacune avec son nombre de recettes ;
  - **Type de plat** : une liste déroulante, car il y en a des centaines. Chaque choix devient une
    **pastille**, et le **×** l'enlève ;
  - **Note minimum** (Toutes, 4,5+, 4,7+, 4,8+) et **Temps maximum** (Tous, 15 min, 30 min, 1 h) ;
  - **« Tout effacer »**, qui n'apparaît que si un filtre est actif.
- **Au-dessus des cartes**, le menu **« Trier par »**.

## Le principe : une seule « fiche de recherche »
Dans `app.js`, l'objet `recherche` contient **tout** ce que l'utilisateur a choisi :
```js
{ q: "courgette", page: 1, tri: "",
  categorie: [], type_plat: ["soupe"], difficulte: ["Facile", "Très facile"], cout: [],
  note_min: "", temps_max: "30" }
```
**À chaque clic**, le même chemin :
1. on modifie la fiche (fonction `basculer` pour les cases et les pastilles) ;
2. on revient à la **page 1**, car les résultats ont changé (`relancer`) ;
3. on envoie **toute** la fiche à l'API :
   `/recherche?q=courgette&difficulte=Facile&difficulte=Très facile&type_plat=soupe&temps_max=30…` ;
4. l'API répond avec les cartes **et** les compteurs (`filtres`) ;
5. on redessine **les deux** : les cartes à droite (`afficher`), les filtres à gauche (`afficherFiltres`).

La page ne calcule **aucun nombre** elle-même : elle affiche ceux de l'API.

## Les règles à connaître
| Règle | Exemple | Pourquoi |
| --- | --- | --- |
| Même filtre = **OU** | Facile + Très facile → **plus** de recettes | on élargit le choix |
| Filtres différents = **ET** | Facile + Bon marché → **moins** de recettes | on affine |
| Un compteur ignore **son propre** filtre | « Facile » coché : « Très facile » garde son nombre | sinon il tomberait à 0 et on ne pourrait plus le cocher |
| Les valeurs à 0 sont cachées… | | inutile de proposer un choix qui ne donne rien |
| … **sauf si elles sont cochées** | | sinon on ne pourrait plus les décocher (voir `valeursAMontrer`) |
| Difficulté et coût dans un ordre logique | Très facile, Facile, Moyenne, Difficile | plus clair que l'ordre des compteurs |

**Le tri** : « Pertinence » n'a de sens que si on a tapé un mot. Sans texte, la page trie par
« Mieux notées », et « Pertinence » est grisé dans le menu (`triEffectif`).

**Un nouveau mot tapé garde les filtres et le tri.** « Tout effacer » enlève les filtres mais garde le mot.
La petite **croix** de la barre de recherche vide le texte et réaffiche toutes les recettes.

## Les questions possibles à l'oral
- **« Pourquoi “facile” dans la barre ne donne pas toutes les recettes faciles ? »** La barre cherche
  des **mots** dans le titre, les ingrédients et les tags (champs `text`). La difficulté est un champ
  `keyword` : on la choisit avec les **cases à cocher**.
- **« Pourquoi Facile + Très facile donne plus de résultats, et Facile + Bon marché moins ? »**
  OU dans un même filtre, ET entre des filtres différents.
- **« Comment les compteurs se mettent-ils à jour ? »** L'API les recalcule à chaque recherche
  (agrégations Elasticsearch), et la page redessine les filtres avec la réponse.
- **« Pourquoi une liste déroulante pour le type de plat ? »** Il y a des centaines de types : des cases
  prendraient tout l'écran. La liste est triée du plus fréquent au moins fréquent.
- **« Pourquoi revenir à la page 1 à chaque filtre ? »** Les résultats ont changé : la page 5
  n'existe peut-être plus.

## À faire sur ton ordinateur
Dans `~/Desktop/marmiton-search` :
```bash
git fetch origin && git checkout etape-6b-filtres && git pull
docker compose up -d --build interface
```
Puis ouvre **http://localhost:8080** (Cmd + Maj + R pour être sûre d'avoir la nouvelle version) et essaie :
1. coche « Facile » : le nombre de recettes baisse, et « Très facile » garde son compteur ;
2. coche aussi « Très facile » : le nombre **remonte** (OU) ;
3. coche « Bon marché » : il **baisse** (ET) ;
4. choisis un type de plat dans la liste, puis enlève-le avec le × ;
5. « 30 min » et « 4,7 et plus » ; puis change le tri ;
6. « Tout effacer ».
