# Doublons vidéo — version web

Version web, prévue pour Docker, de l’outil console [video-doublons](https://github.com/Calvin-Enos/video-doublons). Le moteur compare les vidéos d’après leur contenu (empreinte sonore Chromaprint et images clés), sans tenir compte du nom, de la date ni du format. Rien n’est jamais supprimé : les doublons peuvent être rangés dans `_doublons`, puis restaurés.

Ce dépôt est distinct de `video-doublons`. L’outil console reste la référence de la logique de détection.

## Feuille de route

1. **Moteur de détection** : module Python importable, cache SQLite, catégories, comparaison A/B, rangement et annulation.
2. **API FastAPI** : analyses en tâche de fond, progression en direct, streaming vidéo HTTP Range, actions ranger / annuler.
3. **Miniatures et aperçus** (cette étape) au survol, générés avec ffmpeg et mis en cache.
4. **Dashboard Vue 3 + Vite** : statistiques, galeries de miniatures (badges vert, jaune, orange, rouge, bleu), deux lecteurs synchronisés, comparaison A/B, filtres, mode clair/sombre, export.
5. **Image Docker unique** et compose : vidéos montées en lecture seule, seuls `_doublons` et le cache sont accessibles en écriture, service sur `http://localhost:8080`.
6. **Tests et documentation**.

## Structure

```
backend/video_doublons/       moteur Python (étape 1)
backend/video_doublons_api/   API FastAPI, miniatures et aperçus (étapes 2 et 3)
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
| `VIDEO_DOUBLONS_PARALLELE_MINIATURES` | Générations ffmpeg simultanées (`2` par défaut) |

Principaux points d’entrée :

- `POST /api/analyses` et `POST /api/comparaisons` : lancent un job
- `GET /api/jobs/{id}` et `GET /api/jobs/{id}/evenements` : statut et progression SSE
- `GET /api/jobs/{id}/resultat`, `/stats`, `/videos`, `/groupes`, `/elements` : résultats, filtres, pagination
- `GET /api/videos/flux?chemin=` : lecture avec Range
- `GET /api/videos/miniature?chemin=&taille=` : miniature WebP (80, 160 ou 320)
- `GET /api/videos/apercu?chemin=` : planche d’aperçu au survol
- `GET /api/videos/apercu/meta?chemin=` : colonnes, cases et intervalle de la planche
- `GET /api/jobs/{id}/rangement/apercu` : simulation ancien chemin → `_doublons`
- `POST /api/jobs/{id}/ranger` : `{"confirmer": false}` simule, `{"confirmer": true}` déplace
- `POST /api/jobs/{id}/rangement/annuler` : restaure le dernier rangement

Chaque chemin renvoyé contient `chemin` (absolu), `dossier` (parent) et `nom`. Les vidéos des résultats exposent aussi `miniature`, `miniatures`, `apercu` et `apercu_meta`.

## Miniatures et aperçus

Les miniatures sont des WebP. L’image est prise après le début, en écartant les images trop sombres. Trois largeurs servent le tableau (80), la galerie (160) et un agrandissement (320).

L’aperçu au survol est une **planche** de 8 images (sprite WebP), pas un clip. Le navigateur n’a qu’une requête à faire, l’animation se fait en CSS sans démarrer de décodeur vidéo, et le fichier reste léger même avec beaucoup de cartes. Les métadonnées (`colonnes`, `lignes`, `cases`, `intervalle`) indiquent comment découper la planche.

Le cache est dans `VIDEO_DOUBLONS_CACHE/medias`, jamais à côté des vidéos. La clé combine chemin, taille et date de modification. Après une analyse, les miniatures sont générées en tâche de fond ; un appel HTTP les produit à la demande si elles manquent. Une vidéo illisible reçoit une image de repli, sans faire échouer le job.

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
