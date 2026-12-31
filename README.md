# Doublons vidéo — version web

Version web de l’outil console [video-doublons](https://github.com/Calvin-Enos/video-doublons). Le moteur compare les vidéos d’après leur contenu (empreinte sonore Chromaprint et images clés), sans tenir compte du nom, de la date ni du format. Rien n’est jamais supprimé : les doublons peuvent être rangés dans `_doublons`, puis restaurés.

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

Le service écoute `http://localhost:8080`. Les vidéos sont montées en lecture seule. Seuls `_doublons` et le cache sont accessibles en écriture. Le conteneur tourne sans root et expose un healthcheck sur `/api/sante`.

Le dossier `_doublons` doit exister et être accessible en écriture par l’utilisateur du conteneur (uid 10001). `docker-up.sh` et `docker-up.bat` le créent.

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

L’API refuse tout chemin hors des racines, y compris après résolution d’un lien symbolique.

## Dashboard

![Accueil du dashboard](docs/captures/dashboard_accueil.png)

![Galerie des doublons](docs/captures/dashboard_galerie.png)

![Vue tableau](docs/captures/dashboard_tableau.png)

![Comparaison côte à côte](docs/captures/dashboard_comparaison.png)

![Mode sombre](docs/captures/dashboard_sombre.png)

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
- prévisualiser le rangement (`ancien chemin` vers `_doublons`) avant de confirmer, puis annuler ;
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

**Docker ne range rien.** Le montage des vidéos est en lecture seule. Seul `videos/_doublons` est monté en écriture. Vérifier les droits de ce dossier.

**Comment revenir en arrière ?** Utiliser « Annuler le rangement » dans le dashboard, ou remettre le contenu de `_doublons` à sa place.

## Licence

Le dépôt source [video-doublons](https://github.com/Calvin-Enos/video-doublons) ne publie pas de fichier de licence. Ce dépôt suit la même situation.
