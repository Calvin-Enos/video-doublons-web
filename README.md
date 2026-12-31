# Doublons vidéo — version web

Version web de l’outil console [video-doublons](https://github.com/Calvin-Enos/video-doublons). Le moteur compare les vidéos d’après leur contenu (empreinte sonore Chromaprint et images clés), sans tenir compte du nom, de la date ni du format. Rien n’est jamais supprimé : les doublons vont dans un seul dossier `_doublons` à la racine de l’analyse, puis peuvent être restaurés.

Ce dépôt est distinct de `video-doublons`. L’outil console reste la référence de la logique de détection. Pour le rangement, la version web garde la meilleure définition, puis la durée, le débit et le poids ; la console garde la version la plus légère.

## Feuille de route

1. **Moteur de détection** : module Python importable, cache SQLite, catégories, comparaison A/B, rangement et annulation.
2. **API FastAPI** : analyses en tâche de fond, progression en direct, streaming vidéo HTTP Range, actions ranger / annuler.
3. **Miniatures et aperçus** au survol, générés avec ffmpeg et mis en cache.
4. **Dashboard Vue 3** : statistiques, galerie, tableau, comparaison côte à côte, rangement.
   Le parallélisme est automatique. Les groupes peuvent être ignorés ou corrigés, et chaque rangement reste annulable par lot. `/?demo=1` affiche un jeu simulé d’environ 1 000 vidéos. La visite guidée se relance avec le bouton « ? ». Raccourcis : J/K, 1–9, R, I, Espace, ?.
5. **Image Docker** et compose : service sur `http://localhost:8080`.
6. **Kit de lancement** Windows / Linux et documentation.

## Structure

```
backend/video_doublons/       moteur Python
backend/video_doublons_api/   API FastAPI
frontend/                     dashboard Vue 3
docs/captures/                captures du dashboard
setup.sh / run.sh             installation et lancement Linux / macOS
setup.bat / run.bat           installation et lancement Windows
docker-up.sh / docker-up.bat  démarrage Docker
Dockerfile / docker-compose.yml
```

## Prérequis

- Python 3.10+
- Node.js 20+ et npm, pour compiler le dashboard hors Docker
- ffmpeg et ffprobe (Chromaprint inclus dans les paquets `ffmpeg` habituels)
- Docker et Docker Compose, pour le lancement en conteneur

## Démarrage sans Docker

### Linux / macOS

```bash
chmod +x setup.sh run.sh docker-up.sh
./setup.sh
export VIDEO_DOUBLONS_RACINES="/chemin/des/videos"
./run.sh
```

`./run.sh` crée `.venv` et compile le front s’ils manquent, puis ouvre le service sur `http://127.0.0.1:8000`.

### Windows

1. Double-cliquer sur `setup.bat` pour créer `.venv`, installer les dépendances et compiler le dashboard.
2. Définir le dossier des vidéos, puis lancer `run.bat` :

```bat
set "VIDEO_DOUBLONS_RACINES=D:\Videos"
run.bat
```

Le dashboard est alors sur `http://127.0.0.1:8000`.

## Image Docker

La base est `python:3.12-slim-bookworm`. Elle est un peu plus lourde qu’Alpine, mais les roues NumPy existent pour glibc. Sur Alpine (musl), NumPy devrait être recompilé, et ffmpeg y est moins prévisible. Bookworm slim reste une image légère une fois ffmpeg installé.

Le build est en plusieurs étapes : Node compile le dashboard, puis l’image Python ne garde que le résultat. Le service tourne sans root, avec `tini` comme processus d’init, et un `HEALTHCHECK` sur `/api/sante`.

| Outil ou bibliothèque | Rôle |
|---|---|
| `ffmpeg` | Empreintes d’images, miniatures WebP, bandes d’aperçu |
| `ffprobe` | Durée, définition, codec |
| Chromaprint (`libchromaprint1`, via ffmpeg) | Empreinte sonore |
| `mediainfo` | Lecture manuelle des métadonnées, profil `outils` |
| `libwebp7` | Bibliothèques WebP utilisées par ffmpeg pour les miniatures |
| `tini` | Init : transmet les signaux et récupère les processus fils |
| `tzdata` | Fuseau `TZ`, `Africa/Porto-Novo` par défaut |
| `ca-certificates` | Certificats TLS |

La taille exacte est affichée par la CI après `docker build`. Comptez quelques centaines de Mo, surtout à cause de ffmpeg.

```bash
docker compose build
docker compose up -d
docker compose logs -f
docker compose run --rm outils ffprobe -version
docker compose pull
docker compose up -d --build
```

Sous Linux, montez le dossier vidéo :

```bash
export VIDEO_DOUBLONS_VIDEOS="/home/vous/Videos"
docker compose up -d
```

Sous Windows, avec Docker Desktop et WSL2 :

```bat
set "VIDEO_DOUBLONS_VIDEOS=C:\Users\vous\Videos"
docker compose up -d
```

Le chemin `C:\...` est accepté par Docker Desktop. Dans WSL2, le même dossier se monte aussi comme `/mnt/c/Users/vous/Videos`.

Dépannage :
- `ffmpeg` introuvable hors Docker : installez le paquet système, puis relancez.
- Le healthcheck reste rouge : `docker compose logs doublons`, puis vérifiez que le port 8080 est libre.
- Le rangement ou l’ajout de vidéos échoue : le montage est en lecture-écriture, et `PUID`/`PGID` doivent être ceux du propriétaire du dossier.
- Les limites CPU et mémoire (2 processeurs, 2 Go) laissent de la marge sur un i5 de 8e génération avec 16 Go. Augmentez-les dans `docker-compose.yml` si une analyse est trop lente.

## Démarrage avec Docker

Placer les vidéos dans `./videos`, ou indiquer un autre dossier :

```bash
export VIDEO_DOUBLONS_VIDEOS="/chemin/des/videos"
./docker-up.sh
```

Sous Windows :

```bat
set "VIDEO_DOUBLONS_VIDEOS=D:\Videos"
docker-up.bat
```

Le service écoute `http://localhost:8080`. Les racines vidéo sont montées en lecture-écriture : le navigateur peut y déposer des fichiers, et le rangement déplace les doublons dans le `_doublons` de la racine analysée. Le cache reste dans un volume séparé.

Le processus ne reste pas root. Au démarrage, l’entrée du conteneur prend `PUID` et `PGID` du fichier `.env`, puis lance l’API avec ces identifiants. Ils doivent correspondre au propriétaire du dossier vidéo :

```bash
id -u
id -g
```

Copiez `.env.example` vers `.env` et renseignez ces valeurs. Sous Windows avec Docker Desktop, `PUID=1000` et `PGID=1000` conviennent en général. `docker-up.sh` et `docker-up.bat` créent `_doublons` dans le dossier vidéo.

## Configuration des dossiers

| Variable | Rôle |
|---|---|
| `VIDEO_DOUBLONS_RACINES` | Racines autorisées, séparées par `:`, `,` ou `;` |
| `VIDEO_DOUBLONS_CACHE` | Cache SQLite, miniatures et aperçus |
| `VIDEO_DOUBLONS_FRONT` | Dossier du dashboard compilé |
| `VIDEO_DOUBLONS_HOTE` | Interface d’écoute |
| `VIDEO_DOUBLONS_PORT` | Port |
| `VIDEO_DOUBLONS_PARALLELE_MINIATURES` | Générations ffmpeg simultanées |
| `VIDEO_DOUBLONS_VIDEOS` | Dossier hôte monté dans Docker |
| `PUID` / `PGID` | Identifiants du processus dans le conteneur, ceux du propriétaire des vidéos |
| `TZ` | Fuseau horaire, `Africa/Porto-Novo` par défaut |
| `VIDEO_DOUBLONS_IMPORT_TAILLE_MAX` | Taille maximale d’une vidéo importée, en octets |
| `VIDEO_DOUBLONS_IMPORT_DOSSIER` | Sous-dossier d’import dans la racine, `imports` par défaut |
| `VIDEO_DOUBLONS_IMPORT_TIMEOUT` | Délai d’un téléchargement URL, en secondes |
| `VIDEO_DOUBLONS_IMPORT_REDIRECTIONS` | Nombre maximal de redirections d’une URL |
| `VIDEO_DOUBLONS_IMPORT_URL_PRIVEES` | `1` pour autoriser localhost et les IP privées, par exemple un NAS |

L’API refuse tout chemin hors des racines, y compris après résolution d’un lien symbolique.

## Importer des vidéos

L’onglet **Importer des vidéos** ajoute des fichiers dans une racine autorisée, sans rien supprimer. La destination par défaut est `<racine>/imports/AAAA-MM-JJ/`. Un nom déjà pris reçoit le suffixe ` (2)`. Rien n’est écrit dans `_doublons`.

- **Zone unique** : « Glisse tes vidéos ou un dossier ici, ou clique pour parcourir ». Le clic ouvre le sélecteur de fichiers vidéo en multi-sélection. Le lien **ou choisir un dossier** ouvre le sélecteur de dossier et garde l’arborescence relative. Le dépôt marche aussi sur toute la page, avec un voile ivory et une bordure amber en pointillés.
- **URL** : juste sous la zone, une ou plusieurs URL HTTP(S) directes, une par ligne. Le serveur télécharge en flux, refuse les pages de streaming et les sites qui demandent yt-dlp. localhost et les adresses privées sont refusés, sauf `VIDEO_DOUBLONS_IMPORT_URL_PRIVEES=1` pour un NAS local.
- **File commune** : fichiers, dossiers et URL rejoignent la même file d’import.
- **Disque externe sous Windows** : branchez le disque, la clé USB ou ouvrez le partage réseau dans l’Explorateur. Le navigateur peut alors le lire. Les fichiers sont envoyés par morceaux de 8 Mo, avec reprise, vers le volume vidéo du serveur. Ce volume doit être accessible en lecture-écriture.

L’envoi est limité par `VIDEO_DOUBLONS_IMPORT_TAILLE_MAX`. L’extension et la signature ffprobe sont vérifiées. La file montre la progression, le débit et le statut. L’option **Lancer l’analyse une fois l’import terminé** est cochée par défaut.

![Onglet d’import](docs/captures/dashboard_import.png)

![File d’import](docs/captures/dashboard_import_file.png)

![Dépôt de fichiers](docs/captures/dashboard_import_depot.png)

## Dashboard

![Accueil du dashboard](docs/captures/dashboard_accueil.png)

![Galerie des doublons](docs/captures/dashboard_galerie.png)

![Vue tableau](docs/captures/dashboard_tableau.png)

![Comparaison côte à côte](docs/captures/dashboard_comparaison.png)

![Simulation de rangement](docs/captures/dashboard_rangement.png)

![Visite guidée](docs/captures/dashboard_visite.png)

![Aide clavier](docs/captures/dashboard_aide.png)

![Dashboard sur mobile](docs/captures/dashboard_mobile.png)

Le dashboard permet de :

- lancer une analyse ou une comparaison A/B, suivre la progression et annuler ;
- voir les cartes de stats, la barre de catégories et les pilules de filtre ;
- basculer entre galerie et tableau ;
- survoler une miniature pour l’aperçu animé ;
- comparer deux lecteurs côte à côte ;
- prévisualiser le rangement avant de confirmer, puis annuler ;
- filtrer par dossier, catégorie et recherche ;
- exporter le tableau en CSV.

Les chemins sont affichés en police à chasse fixe : dossier en gris, nom de fichier en gras, chemin complet au survol, bouton copier.

Badges : vert = unique ou original conservé, jaune = simulation, avertissement ou « peut-être coupée », orange = doublon à ranger, rouge = copie exacte ou erreur, bleu = titres et stats.

### Raccourcis du lecteur

Le lecteur Vidstack accepte les raccourcis habituels une fois le focus sur la vidéo : espace pour lecture/pause, flèches pour avancer ou reculer, `f` pour le plein écran, et le menu de vitesse.

## API locale

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
export VIDEO_DOUBLONS_RACINES="/chemin/des/videos"
export VIDEO_DOUBLONS_CACHE="/chemin/du/cache"
export VIDEO_DOUBLONS_FRONT="$PWD/frontend/dist"
python -m video_doublons_api
```

Documentation interactive : `http://127.0.0.1:8000/docs`.

## Tests

```bash
python -m pip install -e ".[dev]"
python -m pytest
cd frontend && npm ci && npm test && npm run build
```

## FAQ

**Le dashboard est vide.** Vérifier `VIDEO_DOUBLONS_RACINES` et que le dossier contient des vidéos. L’API refuse un chemin hors racine.

**Les miniatures restent grises.** ffmpeg doit être installé, avec l’encodeur WebP. Une vidéo illisible reçoit une image de repli.

**Docker ne range rien, ou refuse d’écrire.** Le dossier vidéo est monté en lecture-écriture. Vérifier que `PUID` et `PGID` correspondent au propriétaire du dossier, et que `_doublons` est accessible en écriture pour ces identifiants.

## Rangement dans `_doublons`

Il y a un seul dossier `_doublons` à la racine de l’analyse. Il reprend l’arborescence d’origine. Par exemple, `<racine>\Saison 2024\lot 01\copie du voyage 01.mp4` va dans `<racine>\_doublons\Saison 2024\lot 01\copie du voyage 01.mp4`. Il n’y a pas de `_doublons` dans chaque sous-dossier.

La racine est le dossier analysé. En comparaison A/B, chaque fichier va dans le `_doublons` de sa propre racine, A ou B.

Si la destination existe déjà, le fichier reçoit un suffixe ` (2)`, ` (3)`, etc. La simulation signale ces conflits en tête, avec des chemins relatifs à la racine. Le nouveau chemin commence par `_doublons\`.

L’annulation par lot remet chaque fichier à son chemin d’origine et supprime les dossiers vides créés sous `_doublons`.

Les analyses suivantes ignorent tout dossier nommé `_doublons`, à tous les niveaux.

**Comment revenir en arrière ?** Utiliser « Annuler le rangement » dans le dashboard. Chaque fichier retrouve son chemin d’origine.

## Licence

Le dépôt source [video-doublons](https://github.com/Calvin-Enos/video-doublons) ne publie pas de fichier de licence. Ce dépôt suit la même situation.
