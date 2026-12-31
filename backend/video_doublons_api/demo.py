"""Jeu de démonstration : environ 1 000 entrées, un groupe de 12 copies, chemins Windows longs."""

from __future__ import annotations

from typing import Any, Dict, List


def _video(chemin: str, taille: int, largeur: int, hauteur: int, duree: float = 8.0) -> Dict[str, Any]:
    nom = chemin.replace("\\", "/").split("/")[-1]
    dossier = chemin[: -len(nom) - 1]
    return {
        "chemin": chemin,
        "dossier": dossier,
        "nom": nom,
        "taille": taille,
        "mtime": 1_700_000_000,
        "duree": duree,
        "largeur": largeur,
        "hauteur": hauteur,
        "codec": "h264",
        "debit": taille / duree,
        "a_du_son": True,
        "date": "2024-06-01T12:00:00+00:00",
        "flux": "",
        "miniature": "/demo.webp",
        "apercu": "",
        "apercu_meta": "",
        "bande": "",
    }


def resultat_demo() -> Dict[str, Any]:
    racine = r"D:\Videos\Archives familiales\Saison 2024\Voyage en Bretagne et Normandie"
    original = _video(racine + r"\Copies de travail\original du voyage.mp4", 2_400_000, 1920, 1080, 12)
    copies = []
    membres = [original]
    for i in range(1, 12):
        copie = _video(racine + rf"\Copies de travail\lot {i:02d}\copie du voyage {i:02d}.mp4", 1_800_000 + i * 1000, 1280, 720, 12)
        membres.append(copie)
        copies.append({
            "video": copie,
            "reference": original,
            "categorie": "doublon",
            "a_ranger": True,
            "prudence": "",
            "diff": "même durée, son",
            "score": 0.96,
            "raison": "son, images clés, durée",
        })
    videos: List[Dict[str, Any]] = list(membres)
    groupe = {
        "reference": original,
        "membres": membres,
        "copies": copies,
        "statut": "À traiter",
        "espace_recuperable": sum(c["video"]["taille"] for c in copies),
    }
    groupes = [groupe]
    exactes = []
    for g in range(8):
        garde = _video(racine + rf"\Series\groupe {g:02d}\original.mp4", 900_000, 1280, 720, 9)
        copie = _video(racine + rf"\Series\groupe {g:02d}\copie.mp4", 700_000, 854, 480, 9)
        videos.extend([garde, copie])
        fiche = {
            "video": copie, "reference": garde, "categorie": "copie exacte", "a_ranger": True,
            "prudence": "", "diff": "copie exacte", "score": 1, "raison": "même contenu",
        }
        exactes.append(fiche)
        groupes.append({
            "reference": garde,
            "membres": [garde, copie],
            "copies": [fiche],
            "statut": "À traiter",
            "espace_recuperable": copie["taille"],
        })
    for i in range(972):
        videos.append(_video(racine + rf"\Uniques\clip unique {i:04d}.mp4", 400_000 + i, 640, 360, 6))
    a_ranger = copies + exactes
    espace = sum(item["video"]["taille"] for item in a_ranger)
    return {
        "type": "analyse",
        "demo": True,
        "dossier": {"chemin": racine, "dossier": r"D:\Videos\Archives familiales\Saison 2024", "nom": "Voyage en Bretagne et Normandie"},
        "videos": videos,
        "groupes": groupes,
        "doublons": a_ranger,
        "extraits": [],
        "a_verifier": [],
        "a_ranger": a_ranger,
        "illisibles": [],
        "relations": [],
        "nb_cache": 0,
        "duree_secondes": 0,
        "groupes_traites": 0,
        "groupes_total": len(groupes),
        "stats": {
            "nb_videos": len(videos),
            "nb_groupes": len(groupes),
            "nb_a_ranger": len(a_ranger),
            "espace_recuperable": espace,
            "par_categorie": {"doublon": len(copies), "copie exacte": len(exactes)},
            "nb_illisibles": 0,
        },
    }
