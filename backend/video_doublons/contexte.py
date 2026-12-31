"""État d'une analyse : cache, parallélisme, annulation, processus ffmpeg."""

from __future__ import annotations

import re
import subprocess
import threading
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np

from .constantes import NB_PARALLELE, dossier_cache_defaut
from .modeles import Progression

ProgressionCb = Optional[Callable[[Progression], None]]


class AnalyseAnnulee(Exception):
    """L'analyse a été interrompue par Annulation.annuler()."""


class Annulation:
    """Jeton d'annulation partageable avec FastAPI (un thread d'analyse, un appel HTTP)."""

    def __init__(self) -> None:
        self._event = threading.Event()
        self._verrou = threading.Lock()
        self._en_cours: set = set()

    def annuler(self) -> None:
        with self._verrou:
            self._event.set()
            for proc in list(self._en_cours):
                try:
                    proc.kill()
                except OSError:
                    pass

    def est_annulee(self) -> bool:
        return self._event.is_set()

    def verifier(self) -> None:
        if self._event.is_set():
            raise AnalyseAnnulee("analyse annulée")

    def enregistrer(self, proc: subprocess.Popen) -> None:
        with self._verrou:
            if self._event.is_set():
                proc.kill()
                raise AnalyseAnnulee("analyse annulée")
            self._en_cours.add(proc)

    def retirer(self, proc: subprocess.Popen) -> None:
        with self._verrou:
            self._en_cours.discard(proc)


class Contexte:
    """Regroupe tout l'état mutable d'une passe d'analyse."""

    def __init__(
        self,
        dossier_cache: Optional[Path] = None,
        ssd: bool = False,
        parallele: Optional[int] = None,
        chromaprint: Optional[bool] = None,
        annulation: Optional[Annulation] = None,
        progression: ProgressionCb = None,
    ) -> None:
        self.dossier_cache = Path(dossier_cache) if dossier_cache else dossier_cache_defaut()
        self.ssd = ssd
        self.parallele = parallele or NB_PARALLELE
        self.chromaprint = chromaprint_disponible() if chromaprint is None else chromaprint
        self.annulation = annulation or Annulation()
        self.progression = progression
        self.disque = threading.Lock()
        self.verrou = threading.Lock()
        self.reperes: Dict[Tuple[Path, float], Optional[np.ndarray]] = {}
        self.verrous_video: Dict[Path, threading.Lock] = {}
        self.identiques: Dict[tuple, bool] = {}

    def signaler(self, etape: str, actuel: int, total: int, fichier: str = "", message: str = "") -> None:
        if self.progression:
            self.progression(Progression(etape, actuel, total, fichier, message))

    def verifier(self) -> None:
        self.annulation.verifier()


def chromaprint_disponible() -> bool:
    try:
        r = subprocess.run(
            ["ffmpeg", "-hide_banner", "-muxers"],
            capture_output=True,
            timeout=30,
            stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return re.search(rb"^\s*E\s+chromaprint\b", r.stdout, re.M) is not None


def lancer(ctx: Contexte, cmd: List[str], delai: Optional[float] = None) -> Tuple[int, bytes, bytes]:
    """Lance ffmpeg/ffprobe. Code -1 : délai dépassé ; -2 : impossible de lancer le programme."""
    ctx.verifier()
    try:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except OSError as e:
        return -2, b"", str(e).encode()
    ctx.annulation.enregistrer(proc)
    try:
        out, err = proc.communicate(timeout=delai)
    except subprocess.TimeoutExpired:
        proc.kill()
        out, err = proc.communicate()
        return -1, out, err
    finally:
        ctx.annulation.retirer(proc)
    if ctx.annulation.est_annulee():
        raise AnalyseAnnulee("analyse annulée")
    return proc.returncode, out, err


def outils_disponibles() -> Dict[str, bool]:
    def present(nom: str) -> bool:
        from shutil import which
        return which(nom) is not None

    return {
        "ffmpeg": present("ffmpeg"),
        "ffprobe": present("ffprobe"),
        "chromaprint": chromaprint_disponible() if present("ffmpeg") else False,
    }
