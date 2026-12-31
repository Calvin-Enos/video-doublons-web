"""Seuils et constantes du moteur, alignés sur l'outil console video-doublons."""

from __future__ import annotations

import os
from pathlib import Path

EXT_VIDEOS = {".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm", ".m4v",
              ".mpg", ".mpeg", ".ts", ".m2ts", ".vob"}
NB_PARALLELE = os.cpu_count() or 4
LECTURE_ANTICIPEE_MAX = 400 * 1024 ** 2
VERSION_EMPREINTE = 1

PAS_SON = 1365 / 11025
BLOC_SON = 32
ERREUR_SON_MAX = 0.30
PART_SON_MIN = 0.60

COTE = 64
ECART_HASH_MAX = 10
NB_REPERES = 12
RESSEMBLANCE_MIN = 0.92
PART_AJOUT = 0.25
RESSEMBLANCE_AJOUT = 0.97
PART_IMAGE_MIN = 0.70

SEUIL_EXTRAIT = 0.8
PART_COUPE_MAX = 0.05
PANIER_MAX = 64
NB_DECALAGES = 4
DOSSIER_DOUBLONS = "_doublons"
FFMPEG_DELAI_MIN = 900
FFMPEG_DEBIT_MIN = 5 * 1024 ** 2
TAILLE_IMAGE = COTE * COTE
BLOC_LECTURE = 1024 ** 2


def dossier_cache_defaut() -> Path:
    """Même emplacement que l'outil console : %LOCALAPPDATA%\\video_doublons ou ~/.cache/video_doublons."""
    return Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache") / "video_doublons"
