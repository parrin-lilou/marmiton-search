# Étape 1 : lancer Mongo, Redis et Elasticsearch avec Docker

## Le problème
Notre projet a besoin de 3 logiciels « serveurs ». Les installer à la main serait long,
différent sur Mac et Windows, et chacun aurait des versions différentes.

## La solution : Docker
- Une **image** est un logiciel prêt à l'emploi, téléchargé depuis Docker Hub
  (ex. `mongo:7` = MongoDB version 7).
- Un **conteneur** est une image qui tourne. C'est comme une petite machine isolée.
- **Docker Compose** lit le fichier `docker-compose.yml`, qui décrit tous nos conteneurs,
  et les lance ensemble avec une seule commande : `docker compose up`.

## Ce que contient notre `docker-compose.yml`

| Service | Image | Port | Rôle dans le projet |
| --- | --- | --- | --- |
| `mongo` | `mongo:7` | 27017 | Base de données : garde toutes les recettes |
| `redis` | `redis:7-alpine` | 6379 | Mémoire très rapide : URLs déjà vues, cache |
| `elasticsearch` | `elasticsearch:8.15.1` | 9200 | Moteur de recherche |

Les mots-clés du fichier :
- **`ports: "27017:27017"`** : rend le port du conteneur accessible depuis notre ordinateur
  (utile pour tester depuis Python ou un notebook).
- **`volumes`** : un dossier géré par Docker où les données sont écrites. Sans volume,
  arrêter un conteneur effacerait toutes nos données.
- **`healthcheck`** : une commande que Docker lance régulièrement pour vérifier que le
  service répond. Plus tard, on dira « ne démarre le scraper que quand Mongo est *healthy* ».
- Pour Elasticsearch : `discovery.type=single-node` (un seul serveur au lieu d'un cluster),
  `xpack.security.enabled=false` (pas de mot de passe, acceptable en local uniquement) et
  `ES_JAVA_OPTS` qui limite sa mémoire à 512 Mo pour ne pas saturer nos ordinateurs.
- Pour Redis : `--appendonly yes` fait écrire Redis sur disque. Sans ça, Redis garde tout
  en mémoire et perd tout au redémarrage.

## À faire chacun sur son ordinateur

1. Installer et ouvrir **Docker Desktop**.
2. Récupérer le projet :
   ```bash
   git clone https://github.com/parrin-lilou/marmiton-search.git
   cd marmiton-search
   ```
   (ou `git pull` si vous l'avez déjà)
3. Lancer : `docker compose up -d` (`-d` = en arrière-plan). Le premier lancement
   télécharge les images (environ 1 Go), c'est normal que ce soit long.
4. Vérifier : `docker compose ps` doit afficher les 3 services avec l'état `healthy`.
5. Tester chaque service :
   - Elasticsearch : ouvrir http://localhost:9200 dans le navigateur. On voit un JSON avec
     `"number" : "8.15.1"`.
   - Redis : `docker compose exec redis redis-cli ping` doit répondre `PONG`.
   - Mongo : `docker compose exec mongo mongosh --eval "db.runCommand({ping:1})"` doit
     répondre `{ ok: 1 }`.
6. Arrêter : `docker compose down` (les données restent dans les volumes).

## Questions possibles à l'oral

- **« C'est quoi la différence entre une image et un conteneur ? »**
  L'image est le modèle (comme une classe), le conteneur est une instance qui tourne
  (comme un objet). On peut lancer plusieurs conteneurs depuis la même image.
- **« Que se passe-t-il si tu fais `docker compose down` ? Tu perds tes recettes ? »**
  Non : les données sont dans des volumes, qui ne sont pas supprimés par `down`.
  Seul `docker compose down -v` les efface.
- **« Pourquoi avoir désactivé la sécurité d'Elasticsearch ? »**
  Pour simplifier en local. En production, on l'activerait (mot de passe, HTTPS) et on
  n'exposerait pas le port 9200 sur internet.
- **« À quoi sert le healthcheck ? »**
  Un conteneur « démarré » n'est pas forcément « prêt » (Elasticsearch met ~30 s à
  démarrer). Le healthcheck permet aux autres services d'attendre qu'il soit vraiment prêt.
