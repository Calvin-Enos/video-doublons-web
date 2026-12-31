"""Configuration lue dans l'environnement : racines autorisées et cache."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Sequence

from video_doublons import dossier_cache_defaut


def _decouper(brut: str) -> List[str]:
    morceaux = []
    for bloc in brut.replace(";", os.pathsep).replace(",", os.pathsep).split(os.pathsep):
        texte = bloc.strip()
        if texte:
            morceaux.append(texte)
    return morceaux


@dataclass
class Config:
    racines: List[Path] = field(default_factory=list)
    dossier_cache: Path = field(default_factory=dossier_cache_defaut)

    @classmethod
    def depuis_env(cls) -> "Config":
        racines = [Path(p).expanduser() for p in _decouper(os.environ.get("VIDEO_DOUBLONS_RACINES", ""))]
        cache = os.environ.get("VIDEO_DOUBLONS_CACHE")
        return cls(
            racines=racines,
            dossier_cache=Path(cache).expanduser() if cache else dossier_cache_defaut(),
        )

    @classmethod
    def depuis(cls, racines: Optional[Sequence[os.PathLike | str]] = None,
               dossier_cache: Optional[os.PathLike | str] = None) -> "Config":
        if racines is None and dossier_cache is None:
            return cls.depuis_env()
        return cls(
            racines=[Path(p).expanduser() for p in (racines or [])],
            dossier_cache=Path(dossier_cache).expanduser() if dossier_cache else dossier_cache_defaut(),
        )
