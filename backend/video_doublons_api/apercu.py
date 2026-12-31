"""Aperçu du rangement : ancien chemin vers destination dans _doublons, sans déplacer."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from video_doublons.constantes import DOSSIER_DOUBLONS
from video_doublons.modeles import ResultatAnalyse, ResultatComparaison, categorie_doublon, est_a_ranger
from video_doublons.rangement import _trier_pour_deplacement, destination_libre

from .chemins import chemin_lisible


def apercu_rangement(resultat: ResultatAnalyse | ResultatComparaison,
                     chemins: list[str] | None = None) -> Dict[str, Any]:
    if isinstance(resultat, ResultatComparaison):
        dossier = Path(resultat.dossier_b)
        choisis = [d for d in getattr(resultat, "_a_ranger", []) if est_a_ranger(d)]
    else:
        dossier = Path(resultat.dossier)
        choisis = [d for d in getattr(resultat, "_doublons", []) if est_a_ranger(d)]
    if chemins is not None:
        voulu = {str(Path(c).resolve()) for c in chemins}
        choisis = [d for d in choisis if str(d.video.chemin.resolve()) in voulu]
    destination = dossier / DOSSIER_DOUBLONS
    choisis = _trier_pour_deplacement(choisis)
    prises: set = set()
    deplacements: List[Dict[str, Any]] = []
    octets = 0
    for d in choisis:
        dst = destination_libre(d.video.chemin, dossier, destination, prises)
        deplacements.append({
            "source": chemin_lisible(d.video.chemin),
            "destination": chemin_lisible(dst),
            "taille": d.video.taille,
            "categorie": categorie_doublon(d),
        })
        octets += d.video.taille
    return {
        "simulation": True,
        "dossier": chemin_lisible(dossier),
        "destination": chemin_lisible(destination),
        "nb": len(deplacements),
        "octets": octets,
        "deplacements": deplacements,
    }
