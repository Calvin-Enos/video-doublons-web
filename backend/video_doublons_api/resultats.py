"""Enrichissement des résultats, statistiques, filtres, tri et pagination."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from video_doublons.modeles import ResultatAnalyse, ResultatComparaison

from urllib.parse import quote

from .chemins import chemin_lisible
from .miniatures import liens_media


def _enrichir_video(video: Dict[str, Any]) -> Dict[str, Any]:
    lisible = chemin_lisible(video.get("chemin", ""))
    out = dict(video)
    out["chemin"] = lisible["chemin"]
    out["dossier"] = lisible["dossier"]
    out["nom"] = video.get("nom") or lisible["nom"]
    out["flux"] = f"/api/videos/flux?chemin={quote(lisible['chemin'], safe='')}"
    out.update(liens_media(lisible["chemin"]))
    return out


def _enrichir_doublon(item: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(item)
    if "video" in item:
        out["video"] = _enrichir_video(item["video"])
    if "reference" in item:
        out["reference"] = _enrichir_video(item["reference"])
    if item.get("gardiens"):
        out["gardiens"] = [_enrichir_video(g) for g in item["gardiens"]]
    if item.get("range_ici"):
        out["range_ici"] = chemin_lisible(item["range_ici"])
    if "a" in item and isinstance(item["a"], dict):
        out["a"] = _enrichir_video(item["a"])
    if "b" in item and isinstance(item["b"], dict):
        out["b"] = _enrichir_video(item["b"])
    return out


def enrichir_resultat(resultat: ResultatAnalyse | ResultatComparaison) -> Dict[str, Any]:
    data = resultat.to_dict()
    if data["type"] == "analyse":
        data["dossier"] = chemin_lisible(data["dossier"])
        data["videos"] = [_enrichir_video(v) for v in data["videos"]]
        data["groupes"] = [_enrichir_groupe(g) for g in data["groupes"]]
        data["doublons"] = [_enrichir_doublon(d) for d in data["doublons"]]
        data["extraits"] = [_enrichir_doublon(d) for d in data["extraits"]]
        data["a_verifier"] = [_enrichir_doublon(d) for d in data["a_verifier"]]
        data["a_ranger"] = [_enrichir_doublon(d) for d in data["a_ranger"]]
        data["illisibles"] = [_enrichir_illisible(i) for i in data["illisibles"]]
        data["relations"] = [_enrichir_relation(r) for r in data.get("relations") or []]
    else:
        data["dossier_a"] = chemin_lisible(data["dossier_a"])
        data["dossier_b"] = chemin_lisible(data["dossier_b"])
        data["deja"] = [_enrichir_doublon(d) for d in data["deja"]]
        data["seulement_a"] = [_enrichir_video(v) for v in data["seulement_a"]]
        data["seulement_b"] = [_enrichir_video(v) for v in data["seulement_b"]]
        data["a_verifier"] = [_enrichir_doublon(d) for d in data["a_verifier"]]
        data["a_ranger"] = [_enrichir_doublon(d) for d in data["a_ranger"]]
        data["illisibles_a"] = [_enrichir_illisible(i) for i in data["illisibles_a"]]
        data["illisibles_b"] = [_enrichir_illisible(i) for i in data["illisibles_b"]]
        if data.get("internes_a"):
            data["internes_a"] = _enrichir_bilan(data["internes_a"])
        if data.get("internes_b"):
            data["internes_b"] = _enrichir_bilan(data["internes_b"])
    data["stats"] = stats_depuis(resultat)
    return data


def _enrichir_groupe(groupe: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "reference": _enrichir_video(groupe["reference"]),
        "membres": [_enrichir_video(v) for v in groupe.get("membres") or []],
        "copies": [_enrichir_doublon(c) for c in groupe.get("copies") or []],
    }


def _enrichir_bilan(bilan: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "groupes": [_enrichir_groupe(g) for g in bilan.get("groupes") or []],
        "doublons": [_enrichir_doublon(d) for d in bilan.get("doublons") or []],
        "extraits": [_enrichir_doublon(d) for d in bilan.get("extraits") or []],
        "a_verifier": [_enrichir_doublon(d) for d in bilan.get("a_verifier") or []],
        "a_ranger": [_enrichir_doublon(d) for d in bilan.get("a_ranger") or []],
    }


def _enrichir_illisible(item: Dict[str, str]) -> Dict[str, Any]:
    lisible = chemin_lisible(item["chemin"])
    return {**lisible, "raison": item["raison"]}


def _enrichir_relation(item: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "a": chemin_lisible(item["a"]) if isinstance(item["a"], str) else _enrichir_video(item["a"]),
        "b": chemin_lisible(item["b"]) if isinstance(item["b"], str) else _enrichir_video(item["b"]),
        "genre": item["genre"],
        "note": item.get("note") or "",
    }


def stats_depuis(resultat: ResultatAnalyse | ResultatComparaison) -> Dict[str, Any]:
    data = resultat.to_dict()
    if data["type"] == "analyse":
        videos = data["videos"]
        groupes = data["groupes"]
        a_ranger = data["a_ranger"]
        illisibles = data["illisibles"]
    else:
        videos = data["seulement_a"] + data["seulement_b"] + [d["video"] for d in data["deja"]]
        groupes = []
        if data.get("internes_a"):
            groupes += data["internes_a"].get("groupes") or []
        if data.get("internes_b"):
            groupes += data["internes_b"].get("groupes") or []
        a_ranger = data["a_ranger"]
        illisibles = data["illisibles_a"] + data["illisibles_b"]
    references = set()
    if data["type"] == "analyse":
        references = {g["reference"]["chemin"] for g in data.get("groupes") or []}
    else:
        references = {d["reference"]["chemin"] for d in data.get("deja") or []}
        for groupe in groupes:
            references.add(groupe["reference"]["chemin"])
    par_categorie: Dict[str, int] = {}
    espace = 0
    for item in a_ranger:
        chemin = (item.get("video") or {}).get("chemin") or ""
        if chemin in references:
            continue
        cat = item.get("categorie") or "doublon"
        par_categorie[cat] = par_categorie.get(cat, 0) + 1
        espace += int(item.get("video", {}).get("taille") or 0)
    return {
        "nb_videos": len(videos),
        "nb_groupes": len(groupes),
        "nb_a_ranger": len(a_ranger),
        "espace_recuperable": espace,
        "par_categorie": par_categorie,
        "nb_illisibles": len(illisibles),
    }


def _texte_chemin(item: Dict[str, Any]) -> str:
    if "video" in item and isinstance(item["video"], dict):
        return " ".join([
            item["video"].get("chemin") or "",
            item["video"].get("nom") or "",
            (item.get("reference") or {}).get("chemin") or "",
        ])
    return " ".join([item.get("chemin") or "", item.get("nom") or "", item.get("dossier") or ""])


def _valeur_tri(item: Dict[str, Any], tri: str) -> Any:
    if tri in item and not isinstance(item[tri], dict):
        return item[tri]
    video = item.get("video") if isinstance(item.get("video"), dict) else item
    if tri in ("chemin", "nom", "dossier", "taille", "duree", "largeur", "hauteur"):
        return video.get(tri)
    if tri == "categorie":
        return item.get("categorie") or ""
    return video.get("nom") or ""


def filtrer_trier_paginer(
    elements: Sequence[Dict[str, Any]],
    recherche: Optional[str] = None,
    categorie: Optional[str] = None,
    a_ranger: Optional[bool] = None,
    tri: str = "nom",
    ordre: str = "asc",
    page: int = 1,
    taille: int = 50,
) -> Dict[str, Any]:
    filtres = list(elements)
    if recherche:
        q = recherche.casefold()
        filtres = [e for e in filtres if q in _texte_chemin(e).casefold()]
    if categorie:
        filtres = [e for e in filtres if (e.get("categorie") or "") == categorie]
    if a_ranger is not None:
        filtres = [e for e in filtres if bool(e.get("a_ranger")) is a_ranger]
    inverse = ordre.lower() == "desc"
    filtres.sort(key=lambda e: (_valeur_tri(e, tri) is None, _valeur_tri(e, tri)), reverse=inverse)
    taille = max(1, min(taille, 500))
    page = max(1, page)
    total = len(filtres)
    pages = (total + taille - 1) // taille if total else 0
    debut = (page - 1) * taille
    return {
        "elements": filtres[debut:debut + taille],
        "page": page,
        "taille": taille,
        "total": total,
        "pages": pages,
    }


def lignes_videos(resultat_enrichi: Dict[str, Any]) -> List[Dict[str, Any]]:
    if resultat_enrichi["type"] == "analyse":
        return list(resultat_enrichi["videos"])
    lignes = list(resultat_enrichi["seulement_a"]) + list(resultat_enrichi["seulement_b"])
    for item in resultat_enrichi["deja"]:
        lignes.append(item["video"])
    return lignes


def lignes_groupes(resultat_enrichi: Dict[str, Any]) -> List[Dict[str, Any]]:
    if resultat_enrichi["type"] == "analyse":
        return list(resultat_enrichi["groupes"])
    groupes = []
    for cle in ("internes_a", "internes_b"):
        bloc = resultat_enrichi.get(cle) or {}
        groupes.extend(bloc.get("groupes") or [])
    return groupes


def lignes_elements(resultat_enrichi: Dict[str, Any]) -> List[Dict[str, Any]]:
    if resultat_enrichi["type"] == "analyse":
        vus = set()
        lignes = []
        for item in (resultat_enrichi["doublons"] + resultat_enrichi["extraits"]
                     + resultat_enrichi["a_verifier"] + resultat_enrichi["a_ranger"]):
            cle = item["video"]["chemin"]
            if cle not in vus:
                vus.add(cle)
                lignes.append(item)
        return lignes
    return list(resultat_enrichi["deja"]) + list(resultat_enrichi["a_verifier"])
