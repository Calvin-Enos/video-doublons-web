"""Aperçu du rangement : ancien chemin vers destination dans _doublons, sans déplacer."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from video_doublons.constantes import DOSSIER_DOUBLONS
from video_doublons.modeles import ResultatAnalyse, ResultatComparaison, categorie_doublon
from video_doublons.rangement import _trier_pour_deplacement, conflit_destination, destination_libre
from video_doublons.selection import planifier_rangement

from .chemins import chemin_lisible


def apercu_rangement(resultat: ResultatAnalyse | ResultatComparaison,
                     chemins: list[str] | None = None,
                     conserves: list[str] | None = None) -> Dict[str, Any]:
    if isinstance(resultat, ResultatComparaison):
        dossier = Path(resultat.dossier_b)
    else:
        dossier = Path(resultat.dossier)
    choisis, gardes = planifier_rangement(resultat, chemins, conserves)
    destination = dossier / DOSSIER_DOUBLONS
    choisis = _trier_pour_deplacement(choisis)
    prises: set = set()
    deplacements: List[Dict[str, Any]] = []
    conflits: List[Dict[str, Any]] = []
    octets = 0
    for d in choisis:
        conflit = conflit_destination(d.video.chemin, dossier, destination, prises)
        dst = destination_libre(d.video.chemin, dossier, destination, prises)
        if conflit:
            conflits.append({
                "source": chemin_lisible(d.video.chemin),
                "destination_prevue": chemin_lisible(conflit),
                "destination": chemin_lisible(dst),
            })
        deplacements.append({
            "source": chemin_lisible(d.video.chemin),
            "destination": chemin_lisible(dst),
            "taille": d.video.taille,
            "categorie": categorie_doublon(d),
            "conserve": chemin_lisible(d.ref.chemin),
            "conflit": bool(conflit),
        })
        octets += d.video.taille
    return {
        "simulation": True,
        "dossier": chemin_lisible(dossier),
        "destination": chemin_lisible(destination),
        "nb": len(deplacements),
        "octets": octets,
        "deplacements": deplacements,
        "conserves": [chemin_lisible(c) for c in gardes],
        "conflits": conflits,
        "nb_conflits": len(conflits),
    }
