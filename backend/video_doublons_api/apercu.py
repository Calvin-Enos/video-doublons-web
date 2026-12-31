"""Aperçu du rangement : ancien chemin vers destination dans _doublons, sans déplacer."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from video_doublons.constantes import DOSSIER_DOUBLONS
from video_doublons.modeles import ResultatAnalyse, ResultatComparaison, categorie_doublon
from video_doublons.rangement import (
    _trier_pour_deplacement,
    conflit_destination,
    destination_libre,
    racine_du_fichier,
)
from video_doublons.selection import planifier_rangement

from .chemins import chemin_lisible


def _racines(resultat: ResultatAnalyse | ResultatComparaison) -> List[Path]:
    if isinstance(resultat, ResultatComparaison):
        return [Path(resultat.dossier_a), Path(resultat.dossier_b)]
    return [Path(resultat.dossier)]


def apercu_rangement(resultat: ResultatAnalyse | ResultatComparaison,
                     chemins: list[str] | None = None,
                     conserves: list[str] | None = None) -> Dict[str, Any]:
    racines = _racines(resultat)
    choisis, gardes = planifier_rangement(resultat, chemins, conserves)
    choisis = _trier_pour_deplacement(choisis)
    prises: set = set()
    deplacements: List[Dict[str, Any]] = []
    conflits: List[Dict[str, Any]] = []
    destinations: List[Dict[str, Any]] = []
    vues: set[str] = set()
    octets = 0
    for d in choisis:
        racine = racine_du_fichier(d.video.chemin, racines)
        destination = racine / DOSSIER_DOUBLONS
        conflit = conflit_destination(d.video.chemin, racine, destination, prises)
        dst = destination_libre(d.video.chemin, racine, destination, prises)
        if conflit:
            conflits.append({
                "source": chemin_lisible(d.video.chemin),
                "destination_prevue": chemin_lisible(conflit),
                "destination": chemin_lisible(dst),
                "racine": chemin_lisible(racine),
            })
        deplacements.append({
            "source": chemin_lisible(d.video.chemin),
            "destination": chemin_lisible(dst),
            "taille": d.video.taille,
            "categorie": categorie_doublon(d),
            "conserve": chemin_lisible(d.ref.chemin),
            "racine": chemin_lisible(racine),
            "conflit": bool(conflit),
        })
        cle = str(destination)
        if cle not in vues:
            vues.add(cle)
            destinations.append(chemin_lisible(destination))
        octets += d.video.taille
    dossier = racines[-1] if isinstance(resultat, ResultatComparaison) else racines[0]
    destination = destinations[0] if destinations else chemin_lisible(dossier / DOSSIER_DOUBLONS)
    return {
        "simulation": True,
        "dossier": chemin_lisible(dossier),
        "destination": destination,
        "destinations": destinations or [destination],
        "nb": len(deplacements),
        "octets": octets,
        "deplacements": deplacements,
        "conserves": [chemin_lisible(c) for c in gardes],
        "conflits": conflits,
        "nb_conflits": len(conflits),
    }
