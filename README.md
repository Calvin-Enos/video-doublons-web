# Doublons vidéo — version web

Version web, prévue pour Docker, de l’outil console [video-doublons](https://github.com/Calvin-Enos/video-doublons). Le moteur compare les vidéos d’après leur contenu (empreinte sonore Chromaprint et images clés), sans tenir compte du nom, de la date ni du format. Rien n’est jamais supprimé : les doublons peuvent être rangés dans `_doublons`, puis restaurés.

Ce dépôt est distinct de `video-doublons`. L’outil console reste la référence de la logique de détection.

## Feuille de route

1. **Moteur de détection** : module Python importable, cache SQLite, catégories, comparaison A/B, rangement et annulation.
2. **API FastAPI** (cette étape) : analyses en tâche de fond, progression en direct, streaming vidéo HTTP Range, actions ranger / annuler.
3. **Miniatures et aperçus** au survol, générés avec ffmpeg et mis en cache.
4. **Dashboard Vue 3 + Vite** : statistiques, galeries de miniatures (badges vert, jaune, orange, rouge, bleu), deux lecteurs synchronisés, comparaison A/B, filtres, mode clair/sombre, export.
5. **Image Docker unique** et compose : vidéos montées en lecture seule, seuls `_doublons` et le cache sont accessibles en écriture, service sur `http://localhost:8080`.
6. **Tests et documentation**.

## Structure

```
backend/video_doublons/       moteur Python (étape 1)
backend/video_doublons_api/   API FastAPI (étape 2)
backend/tests/                tests pytest
frontend/                     emplacement du dashboard (étape 4)
```

## Prérequis

- Python 3.10+
- ffmpeg et ffprobe (Chromaprint inclus dans les paquets `ffmpeg` habituels)
- numpy 2+

## Moteur

```python
from video_doublons import Moteur, Annulation

moteur = Moteur(dossier_cache="/chemin/du/cache")
resultat = moteur.analyser("/chemin/des/videos")
journal = moteur.ranger(resultat)
moteur.annuler(journal)
```

## API locale

L’API n’expose que les dossiers listés dans `VIDEO_DOUBLONS_RACINES`. Tout chemin hors de ces racines est refusé, y compris après résolution d’un lien symbolique.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"

export VIDEO_DOUBLONS_RACINES="/chemin/des/videos"
export VIDEO_DOUBLONS_CACHE="/chemin/du/cache"
python -m video_doublons_api
```

Par défaut le service écoute `127.0.0.1:8000`. Documentation interactive : `http://127.0.0.1:8000/docs`.

| Variable | Rôle |
|---|---|
| `VIDEO_DOUBLONS_RACINES` | Racines autorisées, séparées par `:`, `,` ou `;` |
| `VIDEO_DOUBLONS_CACHE` | Dossier du cache SQLite (écriture autorisée) |
| `VIDEO_DOUBLONS_HOTE` | Interface d’écoute (`127.0.0.1` par défaut) |
| `VIDEO_DOUBLONS_PORT` | Port (`8000` par défaut) |

Principaux points d’entrée :

- `POST /api/analyses` et `POST /api/comparaisons` : lancent un job
- `GET /api/jobs/{id}` et `GET /api/jobs/{id}/evenements` : statut et progression SSE
- `GET /api/jobs/{id}/resultat`, `/stats`, `/videos`, `/groupes`, `/elements` : résultats, filtres, pagination
- `GET /api/videos/flux?chemin=` : lecture avec Range
- `GET /api/jobs/{id}/rangement/apercu` : simulation ancien chemin → `_doublons`
- `POST /api/jobs/{id}/ranger` : `{"confirmer": false}` simule, `{"confirmer": true}` déplace
- `POST /api/jobs/{id}/rangement/annuler` : restaure le dernier rangement

Chaque chemin renvoyé contient `chemin` (absolu), `dossier` (parent) et `nom`.

## Tests

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python -m pytest
```

Les tests génèrent de courtes vidéos avec ffmpeg. Le test de parité compare les catégories à celles de l’outil console s’il est disponible (`VIDEO_DOUBLONS_SOURCE` ou `/tmp/video-doublons-src`).

## Licence

Le dépôt source [video-doublons](https://github.com/Calvin-Enos/video-doublons) ne publie pas de fichier de licence. Ce dépôt suit la même situation.
