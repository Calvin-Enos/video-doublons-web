# Doublons vidéo — version web

Version web de l’outil console [video-doublons](https://github.com/Calvin-Enos/video-doublons). Le moteur compare les vidéos d’après leur contenu, sans tenir compte du nom, de la date ni du format. Rien n’est supprimé : les doublons vont dans un seul dossier `_doublons` à la racine analysée, et un rangement peut être annulé.

## Choisir une installation

Deux façons de lancer le dashboard. Docker est recommandé : l’image contient déjà Python, ffmpeg et le dashboard compilé. Sans Docker, la machine doit avoir Python 3.10 ou plus, et ffmpeg pour l’analyse.

| Mode | Quand l’utiliser | Adresse |
|---|---|---|
| Docker | Usage courant, Windows, Linux ou macOS | http://localhost:8080 |
| Sans Docker | Développement, ou machine sans Docker | http://127.0.0.1:8000 |

Les ports sont différents pour pouvoir lancer les deux en même temps : **8080 avec Docker**, **8000 sans Docker**.

## Choisir les dossiers analysés

L’application n’analyse que les dossiers autorisés.

**Sans Docker.** L’appli voit tous les disques Windows, mais seulement les dossiers déclarés dans `VIDEO_DOUBLONS_RACINES`. Plusieurs racines se séparent par `;`. Par défaut, seul `./videos` est autorisé.

```bat
set "VIDEO_DOUBLONS_RACINES=F:\MES Dossiers;D:\Videos"
run.bat
```

**Avec Docker.** Le conteneur ne voit pas les lecteurs Windows. `VIDEO_DOUBLONS_VIDEOS` indique quel dossier Windows partager. Dans l’appli, ce dossier s’appelle `/videos` : saisir `/videos/...`, pas `F:\...`. `VIDEO_DOUBLONS_VIDEOS` ne sert à rien sans Docker.

| | Sans Docker | Avec Docker |
|---|---|---|
| Ce que l’appli voit | Les disques Windows | Seulement le dossier partagé |
| Réglage | `VIDEO_DOUBLONS_RACINES` | `VIDEO_DOUBLONS_VIDEOS` |
| Chemin à saisir | `D:\Videos` | `/videos` |
| Par défaut | `./videos` | `./videos` monté sur `/videos` |

## Docker

### Windows

Prérequis : Docker Desktop, avec le moteur WSL2 démarré.

1. Copier la configuration :

```bat
copy .env.example .env
```

2. Dans `.env`, indiquer le dossier des vidéos, par exemple :

```env
VIDEO_DOUBLONS_VIDEOS=D:\Videos
```

3. Depuis l’invite de commandes **ou** PowerShell, dans le dossier du projet :

```bat
.\docker-up.bat
```

Dans PowerShell, le `.\` est obligatoire. Le script crée `.env` s’il manque, crée le dossier vidéo s’il n’existe pas, puis lance le service.

4. Ouvrir http://localhost:8080

Arrêt :

```bat
docker compose down
```

Mise à jour, après un `git pull` :

```bat
.\docker-up.bat
```

`PUID` et `PGID` sont inutiles sous Windows avec Docker Desktop. Les laisser à `1000` dans `.env`.

### Linux et macOS

Prérequis : Docker et Docker Compose. ffmpeg est dans l’image.

```bash
cp .env.example .env
```

Dans `.env`, renseigner le dossier des vidéos et, sous Linux, les identifiants du propriétaire de ce dossier :

```bash
id -u
id -g
```

```env
VIDEO_DOUBLONS_VIDEOS=/home/vous/Videos
PUID=1000
PGID=1000
```

Puis :

```bash
chmod +x docker-up.sh
./docker-up.sh
```

Ouvrir http://localhost:8080

Arrêt : `docker compose down`. Mise à jour : `git pull` puis `./docker-up.sh`.

`PUID` et `PGID` sont l’utilisateur et le groupe qui doivent pouvoir écrire dans le dossier vidéo. Le conteneur démarre en root, applique ces identifiants, puis lance l’API sans rester root. Si le dossier est un montage Windows où `chown` est impossible, le service journalise un avertissement et continue.

Le rangement crée lui-même `_doublons` à la racine analysée. Il n’est pas nécessaire de créer ce dossier au démarrage.

## Sans Docker

### Windows

Prérequis :

- Windows 10 ou 11
- Python 3.10 à 3.14, installé depuis python.org ou le Microsoft Store. `setup.bat` essaie `py -3.12`, puis `py -3.11`, `py -3.13`, `py -3.10`, puis `python`.
- ffmpeg et ffprobe dans le `PATH`, pour analyser
- Node.js n’est pas obligatoire : le dashboard précompilé est dans `frontend/compile`

1. Double-cliquer sur `setup.bat`, ou dans `cmd` :

```bat
setup.bat
```

Le script essaie `py -3.12`, `py -3.11`, `py -3.13`, `py -3.10`, puis `python`, et garde la première version entre 3.10 et 3.14. Il écrit `setup.log`. En cas d’échec, il affiche le lien de Python 3.12 et la fenêtre reste ouverte. `run.bat` réutilise le `.venv` créé.

2. Lancer le service :

```bat
run.bat
```

Pour autoriser d’autres dossiers, voir « Choisir les dossiers analysés ».

3. Ouvrir http://127.0.0.1:8000

### Linux et macOS

Prérequis : Python 3.10+, ffmpeg et ffprobe. Node.js seulement si vous voulez recompiler le dashboard.

```bash
chmod +x setup.sh run.sh
./setup.sh
./run.sh
```

Ouvrir http://127.0.0.1:8000

## Utilisation

1. **Analyser** un dossier autorisé, ou comparer deux dossiers A/B. La progression s’affiche, et l’analyse peut être annulée.
2. **Importer** seulement ce qui n’est pas déjà sur un disque accessible. Voir « Importer des vidéos ».
3. **Ranger** les doublons. La simulation montre les déplacements avant confirmation. Tout va dans un seul `_doublons` à la racine analysée, en gardant l’arborescence. Exemple : `Saison 2024\lot 01\copie.mp4` devient `_doublons\Saison 2024\lot 01\copie.mp4`.
4. **Annuler** un rangement depuis le panneau Historique, lot par lot. Chaque fichier reprend son chemin d’origine.

Les analyses ignorent tout dossier nommé `_doublons`.

## Importer des vidéos

L’import par URL sert uniquement à télécharger une vidéo depuis Internet, en `http` ou `https`.

Si les vidéos sont déjà sur un disque, n’importez rien : saisissez le chemin du dossier à analyser. Vous pouvez aussi glisser des fichiers dans la zone d’import. Ils sont alors copiés dans `imports/AAAA-MM-JJ`.

![Accueil du dashboard](docs/captures/dashboard_accueil.png)

![Onglet d’import](docs/captures/dashboard_import.png)

![Simulation de rangement](docs/captures/dashboard_rangement.png)

![Historique des rangements](docs/captures/dashboard_historique.png)

![Meilleure résolution](docs/captures/dashboard_resolution.png)

## Variables

| Variable | Rôle |
|---|---|
| `VIDEO_DOUBLONS_RACINES` | Racines autorisées hors Docker, séparées par `:`, `,` ou `;` |
| `VIDEO_DOUBLONS_VIDEOS` | Dossier hôte monté dans Docker sur `/videos` |
| `VIDEO_DOUBLONS_CACHE` | Cache SQLite, miniatures et aperçus |
| `VIDEO_DOUBLONS_FRONT` | Dossier du dashboard compilé |
| `VIDEO_DOUBLONS_HOTE` | Interface d’écoute |
| `VIDEO_DOUBLONS_PORT` | Port : 8000 sans Docker, 8080 dans l’image |
| `VIDEO_DOUBLONS_PARALLELE_MINIATURES` | Générations ffmpeg simultanées |
| `PUID` / `PGID` | Identifiants d’écriture dans le conteneur. Inutiles sous Windows |
| `TZ` | Fuseau horaire, `Africa/Porto-Novo` par défaut |
| `VIDEO_DOUBLONS_IMPORT_TAILLE_MAX` | Taille maximale d’une vidéo importée, en octets |
| `VIDEO_DOUBLONS_IMPORT_DOSSIER` | Sous-dossier d’import, `imports` par défaut |
| `VIDEO_DOUBLONS_IMPORT_TIMEOUT` | Délai d’un téléchargement URL, en secondes |
| `VIDEO_DOUBLONS_IMPORT_REDIRECTIONS` | Nombre maximal de redirections d’une URL |
| `VIDEO_DOUBLONS_IMPORT_URL_PRIVEES` | `1` pour autoriser localhost et les IP privées |

Dans Docker, le dossier partagé apparaît sous `/videos`.

## Dépannage

**`setup.bat` dit qu’aucune version compatible n’est trouvée.** Installer Python 3.12 depuis https://www.python.org/downloads/release/python-31210/ et cocher « Add python.exe to PATH ». Les versions 3.10 à 3.14 sont acceptées. Le détail est dans `setup.log`.

**`setup.bat` s’arrêtait dès que Node.js manquait.** Node n’est plus obligatoire. Si `frontend/compile` est présent, l’installation continue.

**La fenêtre se fermait trop vite.** En cas d’échec, `setup.bat`, `run.bat` et `docker-up.bat` marquent une pause, sauf si `CI` ou `VIDEO_DOUBLONS_SANS_PAUSE` est défini.

**`docker-up.bat` ne fait rien dans PowerShell.** Lancer `.\docker-up.bat`, pas `docker-up.bat`.

**Le conteneur ne démarre pas, `./videos` est absent.** `docker-up.bat` et `docker-up.sh` créent le dossier. Sinon : `mkdir videos`.

**Le healthcheck Docker reste rouge.** `docker compose logs doublons`. Vérifier que le port 8080 est libre. L’adresse Docker est http://localhost:8080, pas le port 8000.

**Le rangement Docker échoue sous Linux.** `PUID` et `PGID` doivent être ceux du propriétaire du dossier vidéo (`id -u` et `id -g`).

**Le rangement Docker sous Windows.** Ne pas régler `PUID`/`PGID` pour un dossier Windows. Si `chown` est refusé sur le montage, le journal du conteneur l’indique et le service continue.

**`ffmpeg` introuvable hors Docker.** Le dashboard démarre quand même. Installer ffmpeg, puis rouvrir le terminal pour analyser et générer les miniatures.

**« chemin hors des racines autorisées ».** Le dossier demandé n’est pas sous une racine autorisée. Sans Docker, ajoutez-le à `VIDEO_DOUBLONS_RACINES`, puis relancez `run.bat`. Avec Docker, saisissez un chemin sous `/videos`, et vérifiez que `VIDEO_DOUBLONS_VIDEOS` pointe vers le bon dossier Windows.

**Le dashboard est vide.** Vérifier la racine : `VIDEO_DOUBLONS_RACINES` sans Docker, `VIDEO_DOUBLONS_VIDEOS` avec Docker.

## Tests

```bash
python -m pip install -e ".[dev]"
python -m pytest
cd frontend && npm ci && npm test && npm run build
```

La CI exécute aussi `setup.bat` puis `run.bat` sur Windows, et `docker compose up -d --build` sur Ubuntu.

## Licence

Le dépôt source [video-doublons](https://github.com/Calvin-Enos/video-doublons) ne publie pas de fichier de licence. Ce dépôt suit la même situation.
