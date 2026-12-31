# Doublons vidéo — version web

Version web, prévue pour Docker, de l’outil console [video-doublons](https://github.com/Calvin-Enos/video-doublons). Le moteur compare les vidéos d’après leur contenu (empreinte sonore Chromaprint et images clés), sans tenir compte du nom, de la date ni du format. Rien n’est jamais supprimé : les doublons peuvent être rangés dans `_doublons`, puis restaurés.

Ce dépôt est distinct de `video-doublons`. L’outil console reste la référence de la logique de détection.

## Feuille de route

1. **Moteur de détection** (cette étape) : module Python importable, cache SQLite, catégories, comparaison A/B, rangement et annulation.
2. **API FastAPI** : analyses en tâche de fond, progression en direct, streaming vidéo HTTP Range, actions ranger / annuler.
3. **Miniatures et aperçus** au survol, générés avec ffmpeg et mis en cache.
4. **Dashboard Vue 3 + Vite** : statistiques, galeries de miniatures (badges vert, jaune, orange, rouge, bleu), deux lecteurs synchronisés, comparaison A/B, filtres, mode clair/sombre, export.
5. **Image Docker unique** et compose : vidéos montées en lecture seule, seuls `_doublons` et le cache sont accessibles en écriture, service sur `http://localhost:8080`.
6. **Tests et documentation**.

## Structure

```
backend/video_doublons/   moteur Python (étape 1)
backend/tests/            tests pytest
frontend/                 emplacement du dashboard (étape 4)
```

## Prérequis

- Python 3.10+
- ffmpeg et ffprobe (Chromaprint inclus dans les paquets `ffmpeg` habituels)
- numpy 2+

## Moteur

```python
from video_doublons import Moteur, Annulation

moteur = Moteur(dossier_cache="/chemin/du/cache")
annulation = Annulation()

def progression(p):
    print(p.etape, p.actuel, p.total, p.fichier)

resultat = moteur.analyser("/chemin/des/videos", progression=progression, annulation=annulation)
print(resultat.to_dict())  # JSON

journal = moteur.ranger(resultat)
moteur.annuler(journal)
```

Comparaison de deux dossiers (A référence, B contrôlé) :

```python
bilan = moteur.comparer_dossiers("/archive", "/nouveau", internes=True)
```

Les résultats publics (`ResultatAnalyse`, `ResultatComparaison`, `JournalRangement`, `Progression`) se sérialisent avec `to_dict()`. Une analyse en cours s’interrompt avec `Annulation.annuler()`. `analyser_iter` et `comparer_dossiers_iter` produisent la progression puis le résultat, pour un branchement FastAPI.

Catégories : copie exacte, doublon, peut-être coupée, extrait. Les paires douteuses restent dans « à vérifier » et ne sont pas rangées.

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
