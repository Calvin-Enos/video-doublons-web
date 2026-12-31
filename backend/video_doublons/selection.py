"""Choix de la vidéo conservée et garde-fou : un groupe ne peut pas être vidé."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from .modeles import Doublon, ResultatAnalyse, ResultatComparaison, est_a_ranger


class RangementRefuse(ValueError):
    """Le rangement demandé viderait un groupe ou déplacerait la vidéo conservée."""


def _cle(chemin: str | Path) -> str:
    try:
        return str(Path(chemin).resolve())
    except OSError:
        return str(chemin)


def groupes_a_proteger(resultat: ResultatAnalyse | ResultatComparaison) -> List[Tuple[str, List[str]]]:
    """Chaque groupe : chemin conservé par défaut, puis tous les membres."""
    groupes: List[Tuple[str, List[str]]] = []
    if isinstance(resultat, ResultatAnalyse):
        for groupe in resultat.groupes:
            membres = [_cle(m["chemin"]) for m in groupe.get("membres") or []]
            if len(membres) > 1:
                groupes.append((_cle(groupe["reference"]["chemin"]), membres))
        return groupes

    par_ref: Dict[str, List[str]] = {}
    for item in resultat.deja:
        ref = _cle(item["reference"]["chemin"])
        video = _cle(item["video"]["chemin"])
        membres = par_ref.setdefault(ref, [ref])
        if video not in membres:
            membres.append(video)
    groupes.extend((ref, membres) for ref, membres in par_ref.items() if len(membres) > 1)
    internes = resultat.internes_b or {}
    for groupe in internes.get("groupes") or []:
        membres = [_cle(m["chemin"]) for m in groupe.get("membres") or []]
        if len(membres) > 1:
            groupes.append((_cle(groupe["reference"]["chemin"]), membres))
    return groupes


def _conserves_choisis(
    groupes: Sequence[Tuple[str, List[str]]],
    conserves: Optional[Iterable[str]],
) -> Dict[str, str]:
    choix = {ref: ref for ref, _membres in groupes}
    if not conserves:
        return choix
    demandes = [_cle(c) for c in conserves]
    for demande in demandes:
        trouve = False
        for ref, membres in groupes:
            if demande in membres:
                choix[ref] = demande
                trouve = True
                break
        if not trouve:
            raise RangementRefuse("la vidéo à conserver n'appartient à aucun groupe")
    return choix


def planifier_rangement(
    resultat: ResultatAnalyse | ResultatComparaison,
    chemins: Optional[Sequence[str]] = None,
    conserves: Optional[Sequence[str]] = None,
) -> Tuple[List[Doublon], List[str]]:
    """Retourne les doublons à déplacer et les chemins conservés.

    Refuse de déplacer la vidéo conservée et de ranger tous les membres d'un groupe.
    """
    videos = {_cle(v.chemin): v for v in getattr(resultat, "_videos", [])}
    if isinstance(resultat, ResultatComparaison):
        candidats = list(getattr(resultat, "_a_ranger", []) or [])
    else:
        candidats = list(getattr(resultat, "_doublons", []) or [])
    groupes = groupes_a_proteger(resultat)
    choix = _conserves_choisis(groupes, conserves)
    gardes = set(choix.values())

    par_chemin = {_cle(d.video.chemin): d for d in candidats}
    a_deplacer: Dict[str, Doublon] = {}
    for doublon in candidats:
        chemin = _cle(doublon.video.chemin)
        if chemin in gardes or not est_a_ranger(doublon):
            continue
        a_deplacer[chemin] = doublon

    for ref, membres in groupes:
        garde = choix[ref]
        defaut = ref
        if garde == defaut:
            continue
        # L'ancienne référence devient un doublon de la nouvelle vidéo conservée.
        if defaut in gardes or defaut not in videos or garde not in videos:
            continue
        if defaut not in a_deplacer:
            a_deplacer[defaut] = Doublon(videos[defaut], videos[garde], "", "copie exacte")

    if chemins is not None:
        voulu = {_cle(c) for c in chemins}
        for _ref, membres in groupes:
            if membres and all(m in voulu for m in membres):
                raise RangementRefuse("impossible de ranger tous les membres d'un groupe")
        if voulu & gardes:
            raise RangementRefuse("la vidéo conservée ne peut pas être rangée")
        a_deplacer = {chemin: d for chemin, d in a_deplacer.items() if chemin in voulu}

    bouges = set(a_deplacer)
    for _ref, membres in groupes:
        if membres and all(m in bouges for m in membres):
            raise RangementRefuse("impossible de ranger tous les membres d'un groupe")

    conserves_finaux = [choix[ref] for ref, _membres in groupes]
    return list(a_deplacer.values()), conserves_finaux
