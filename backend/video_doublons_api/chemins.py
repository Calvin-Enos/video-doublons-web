"""Contrôle des chemins : racines autorisées, traversée, liens symboliques sortants."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, List

from fastapi import HTTPException

from video_doublons.constantes import DOSSIER_DOUBLONS


class CheminRefuse(HTTPException):
    def __init__(self, detail: str) -> None:
        super().__init__(status_code=403, detail=detail)


def racines_resolues(racines: Iterable[Path]) -> List[Path]:
    resolues = []
    for racine in racines:
        try:
            resolues.append(Path(racine).expanduser().resolve())
        except OSError as e:
            raise CheminRefuse(f"racine illisible : {racine} ({e})") from e
    return resolues


def _sous(chemin: Path, racine: Path) -> bool:
    try:
        chemin.relative_to(racine)
        return True
    except ValueError:
        return False


def resoudre_autorise(brut: str, racines: List[Path], doit_exister: bool = True) -> Path:
    """Résout un chemin et refuse tout ce qui sort des racines, y compris via un lien symbolique."""
    if not brut or not str(brut).strip():
        raise HTTPException(status_code=400, detail="chemin vide")
    if not racines:
        raise CheminRefuse("aucune racine autorisée n'est configurée (VIDEO_DOUBLONS_RACINES)")
    candidat = Path(brut).expanduser()
    try:
        resolu = candidat.resolve(strict=False)
    except OSError as e:
        raise CheminRefuse(f"chemin illisible : {brut} ({e})") from e
    autorisees = racines_resolues(racines)
    if not any(resolu == r or _sous(resolu, r) for r in autorisees):
        raise CheminRefuse("chemin hors des racines autorisées")
    if doit_exister and not resolu.exists():
        raise HTTPException(status_code=404, detail=f"chemin introuvable : {resolu}")
    return resolu


def dossier_autorise(brut: str, racines: List[Path]) -> Path:
    chemin = resoudre_autorise(brut, racines, doit_exister=True)
    if not chemin.is_dir():
        raise HTTPException(status_code=400, detail=f"ce n'est pas un dossier : {chemin}")
    return chemin


def fichier_autorise(brut: str, racines: List[Path]) -> Path:
    chemin = resoudre_autorise(brut, racines, doit_exister=True)
    if not chemin.is_file():
        raise HTTPException(status_code=400, detail=f"ce n'est pas un fichier : {chemin}")
    return chemin


def verifier_ecriture_doublons(destination: Path, racines: List[Path]) -> Path:
    """Le rangement n'écrit que dans un dossier _doublons situé sous une racine autorisée."""
    resolu = resoudre_autorise(str(destination), racines, doit_exister=False)
    if resolu.name != DOSSIER_DOUBLONS and DOSSIER_DOUBLONS not in resolu.parts:
        raise CheminRefuse("écriture autorisée uniquement dans _doublons")
    return resolu


def chemin_lisible(chemin: Path | str) -> dict:
    p = Path(chemin)
    return {
        "chemin": str(p),
        "dossier": str(p.parent),
        "nom": p.name,
    }
