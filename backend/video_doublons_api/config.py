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
    parallele_miniatures: int = 2
    import_taille_max: int = 8 * 1024 ** 3
    import_dossier: str = "imports"
    import_timeout: float = 60
    import_redirections: int = 3

    @classmethod
    def depuis_env(cls) -> "Config":
        racines = [Path(p).expanduser() for p in _decouper(os.environ.get("VIDEO_DOUBLONS_RACINES", ""))]
        cache = os.environ.get("VIDEO_DOUBLONS_CACHE")
        parallele = os.environ.get("VIDEO_DOUBLONS_PARALLELE_MINIATURES", "2")
        try:
            nb = max(1, int(parallele))
        except ValueError:
            nb = 2
        try:
            taille = max(1, int(os.environ.get("VIDEO_DOUBLONS_IMPORT_TAILLE_MAX", str(8 * 1024 ** 3))))
        except ValueError:
            taille = 8 * 1024 ** 3
        try:
            timeout = max(1.0, float(os.environ.get("VIDEO_DOUBLONS_IMPORT_TIMEOUT", "60")))
        except ValueError:
            timeout = 60
        try:
            redirs = max(0, int(os.environ.get("VIDEO_DOUBLONS_IMPORT_REDIRECTIONS", "3")))
        except ValueError:
            redirs = 3
        return cls(
            racines=racines,
            dossier_cache=Path(cache).expanduser() if cache else dossier_cache_defaut(),
            parallele_miniatures=nb,
            import_taille_max=taille,
            import_dossier=os.environ.get("VIDEO_DOUBLONS_IMPORT_DOSSIER", "imports") or "imports",
            import_timeout=timeout,
            import_redirections=redirs,
        )

    @classmethod
    def depuis(cls, racines: Optional[Sequence[os.PathLike | str]] = None,
               dossier_cache: Optional[os.PathLike | str] = None,
               parallele_miniatures: Optional[int] = None) -> "Config":
        if racines is None and dossier_cache is None and parallele_miniatures is None:
            return cls.depuis_env()
        return cls(
            racines=[Path(p).expanduser() for p in (racines or [])],
            dossier_cache=Path(dossier_cache).expanduser() if dossier_cache else dossier_cache_defaut(),
            parallele_miniatures=max(1, parallele_miniatures or 2),
            import_taille_max=int(os.environ.get("VIDEO_DOUBLONS_IMPORT_TAILLE_MAX", str(8 * 1024 ** 3)) or 8 * 1024 ** 3),
            import_dossier=os.environ.get("VIDEO_DOUBLONS_IMPORT_DOSSIER", "imports") or "imports",
        )
