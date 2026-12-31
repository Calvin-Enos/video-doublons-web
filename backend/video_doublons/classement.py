"""Groupes de doublons, extraits, comparaison de deux dossiers."""

from __future__ import annotations

import os
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .comparaison import Familles, meme_contenu, note_son, ordre
from .constantes import PART_COUPE_MAX
from .contexte import Contexte
from .modeles import (
    Doublon,
    Relation,
    Video,
    categorie_doublon,
    doublon_public,
    est_a_ranger,
    formater_duree,
    video_publique,
)


def cle_conservation(v: Video, complete: float, sonore: bool):
    """Meilleure version d'abord : définition, durée, débit, poids, puis chemin le plus court.

    Une version coupée, ou muette alors qu'une autre a du son, passe après.
    L'outil console garde au contraire la plus légère ; ici on garde la meilleure image.
    """
    return (
        v.duree < complete,
        sonore and not v.a_du_son,
        -(v.largeur * v.hauteur),
        -v.duree,
        -v.debit,
        -v.taille,
        len(str(v.chemin)),
        str(v.chemin),
    )


def grouper(videos: List[Video], relations: List[Relation]) -> List[List[int]]:
    familles = Familles(len(videos))
    for r in relations:
        if r.genre == "doublon":
            familles.unir(r.a, r.b)
    groupes = defaultdict(list)
    for n in range(len(videos)):
        groupes[familles.racine(n)].append(n)

    def trier(groupe: List[int]) -> List[int]:
        complete = (1 - PART_COUPE_MAX) * max(videos[n].duree for n in groupe)
        sonore = any(videos[n].a_du_son for n in groupe)
        return sorted(groupe, key=lambda n: cle_conservation(videos[n], complete, sonore))

    res = [trier(g) for g in groupes.values() if len(g) > 1]
    return sorted(res, key=lambda g: -sum(videos[n].taille for n in g[1:]))


def comparer_a_ref(ctx: Contexte, ref: Video, v: Video) -> Doublon:
    try:
        if os.path.samefile(v.chemin, ref.chemin):
            return Doublon(v, ref, "même fichier sur le disque (lien physique)", "lien physique")
    except OSError:
        pass
    if meme_contenu(ctx, v, ref):
        return Doublon(v, ref, "", "copie exacte")
    ecart = v.duree - ref.duree
    diff = "même durée" if abs(ecart) < 1 else f"{'+' if ecart > 0 else '-'}{formater_duree(abs(ecart))}"
    note, prudence = note_son(ctx, ref, v), ""
    if note == "son différent":
        prudence = note
    elif note == "avec son":
        prudence = "★ est muette"
    elif ecart > PART_COUPE_MAX * ref.duree:
        prudence = "plus longue"
    elif -ecart > PART_COUPE_MAX * ref.duree:
        prudence = "peut-être coupée"
    return Doublon(v, ref, prudence, diff + (f", {note}" if note else ""))


def trouver_extraits(videos: List[Video], relations: List[Relation], doublons: List[Doublon],
                     groupes: List[List[int]]) -> List[Doublon]:
    sources: Dict[Path, List[Video]] = {}
    for r in relations:
        if r.genre != "extrait":
            continue
        a, b = videos[r.a], videos[r.b]
        court, long = (a, b) if a.duree <= b.duree else (b, a)
        liste = sources.setdefault(court.chemin, [])
        if all(v.chemin != long.chemin for v in liste):
            liste.append(long)
    if not sources:
        return []
    par_chemin = {v.chemin: v for v in videos}
    par_video = {d.video.chemin: d for d in doublons}
    copies_gardees = {d.ref.chemin for d in doublons if not est_a_ranger(d)}
    liens = set()
    for g in groupes:
        for n in g:
            for m in g:
                if n != m:
                    try:
                        if os.path.samefile(videos[n].chemin, videos[m].chemin):
                            liens.update((videos[n].chemin, videos[m].chemin))
                    except OSError:
                        pass
    for d in doublons:
        if d.prudence.startswith("même fichier"):
            liens.update((d.video.chemin, d.ref.chemin))

    def protege_extrait(chemin: Path) -> bool:
        return chemin in copies_gardees or chemin in liens

    def reste_ici(chemin: Path) -> bool:
        if chemin in sources:
            return protege_extrait(chemin)
        d = par_video.get(chemin)
        return d is None or not est_a_ranger(d)

    def representant(chemin: Path, vus: frozenset = frozenset()) -> Optional[Video]:
        if chemin in vus:
            return None
        vus = vus | {chemin}
        if reste_ici(chemin):
            return par_chemin[chemin]
        if chemin in sources:
            for s in sources[chemin]:
                trouve = representant(s.chemin, vus)
                if trouve:
                    return trouve
        d = par_video.get(chemin)
        if d is not None:
            return representant(d.ref.chemin, vus)
        return None

    resultat = []
    for chemin in sorted(sources, key=lambda c: (par_chemin[c].duree, str(c))):
        v = par_chemin[chemin]
        gardiens = sources[chemin]
        ref = None
        for s in gardiens:
            if reste_ici(s.chemin) and s.chemin not in sources:
                ref = s
                break
        if ref is None:
            for s in gardiens:
                ref = representant(s.chemin)
                if ref:
                    break
        protege = ""
        if chemin in copies_gardees:
            protege = "★ d'un groupe dont une copie reste en place"
        elif chemin in liens:
            protege = "même fichier sur le disque (lien physique)"
        elif ref is None:
            protege = "aucune vidéo complète ne resterait en place"
        existant = par_video.get(chemin)
        if existant is not None:
            if not protege:
                existant.extrait = True
                existant.gardiens = gardiens
                if ref is not None and not est_a_ranger(existant):
                    existant.ref = ref
            continue
        resultat.append(Doublon(v, ref or gardiens[0], "", "extrait", extrait=True, protege=protege,
                                gardiens=gardiens))
    return resultat


def simplifier(relations: List[Relation], groupes: List[List[int]]) -> List[Relation]:
    chef = {n: g[0] for g in groupes for n in g}
    vues, res = set(), []
    for r in sorted(relations, key=lambda r: ((chef.get(r.a, r.a) != r.a) + (chef.get(r.b, r.b) != r.b), r.a, r.b)):
        cle = frozenset((chef.get(r.a, r.a), chef.get(r.b, r.b)))
        if len(cle) == 2 and cle not in vues:
            vues.add(cle)
            res.append(r)
    return res


def gain(copies: List[Doublon]) -> int:
    return sum(d.video.taille for d in copies if est_a_ranger(d))


def construire_bilan(ctx: Contexte, videos: List[Video], relations: List[Relation]) -> dict:
    """Même assemblage que l'affichage console, sans impression."""
    groupes = grouper(videos, relations)
    fiches = [[comparer_a_ref(ctx, videos[g[0]], videos[n]) for n in g[1:]] for g in groupes]
    fiches.sort(key=gain, reverse=True)
    extraits_rel = simplifier([r for r in relations if r.genre == "extrait"], groupes)
    douteux = simplifier([r for r in relations if r.genre == "verifier"], groupes)
    doublons = [d for copies in fiches for d in copies]
    trouves = trouver_extraits(videos, relations, doublons, groupes)
    doublons = doublons + trouves
    groupes_publics = []
    for g, copies in zip(groupes, fiches):
        groupes_publics.append({
            "reference": video_publique(videos[g[0]]),
            "membres": [video_publique(videos[n]) for n in g],
            "copies": [doublon_public(d) for d in copies],
        })
    a_verifier = [{
        "note": r.note,
        "a": video_publique(videos[r.a]),
        "b": video_publique(videos[r.b]),
    } for r in douteux]
    extraits_publics = [doublon_public(d) for d in doublons if d.extrait]
    return {
        "groupes_idx": groupes,
        "fiches": fiches,
        "doublons": doublons,
        "extraits_rel": extraits_rel,
        "douteux": douteux,
        "groupes": groupes_publics,
        "a_verifier": a_verifier,
        "extraits": extraits_publics,
        "a_ranger": [d for d in doublons if est_a_ranger(d)],
    }


def _est_sous(chemin: Path, dossier: Path) -> bool:
    try:
        chemin.resolve().relative_to(dossier.resolve())
        return True
    except (OSError, ValueError):
        return False


def camp_video(v: Video, dossier_a: Path, dossier_b: Path) -> str:
    a, b = dossier_a.resolve(), dossier_b.resolve()
    if _est_sous(b, a) and b != a:
        return "B" if _est_sous(v.chemin, b) else "A"
    if _est_sous(a, b) and a != b:
        return "A" if _est_sous(v.chemin, a) else "B"
    return "A" if _est_sous(v.chemin, a) else "B"


def exclure_si_imbrique(dossier: Path, autre: Path) -> Optional[List[Path]]:
    if _est_sous(autre, dossier) and autre.resolve() != dossier.resolve():
        return [autre]
    return None


def _ref_a_dans_famille(videos: List[Video], membres: List[int], camps: List[str]) -> Optional[Video]:
    indices = [n for n in membres if camps[n] == "A"]
    if not indices:
        return None
    complete = (1 - PART_COUPE_MAX) * max(videos[n].duree for n in indices)
    sonore = any(videos[n].a_du_son for n in indices)
    return videos[sorted(indices, key=lambda n: cle_conservation(videos[n], complete, sonore))[0]]


def classer_comparaison(ctx: Contexte, videos: List[Video], relations: List[Relation],
                        dossier_a: Path, dossier_b: Path) -> dict:
    camps = [camp_video(v, dossier_a, dossier_b) for v in videos]
    familles = Familles(len(videos))
    for r in relations:
        if r.genre == "doublon":
            familles.unir(r.a, r.b)
    groupes: Dict[int, List[int]] = defaultdict(list)
    for n in range(len(videos)):
        groupes[familles.racine(n)].append(n)

    extraits_b: Dict[Path, Video] = {}
    verifs_b: Dict[Path, Tuple[Video, str]] = {}
    for r in relations:
        va, vb = videos[r.a], videos[r.b]
        ca, cb = camps[r.a], camps[r.b]
        if ca == cb:
            continue
        if r.genre == "extrait":
            court, long = (va, vb) if va.duree <= vb.duree else (vb, va)
            if camp_video(court, dossier_a, dossier_b) == "B" and camp_video(long, dossier_a, dossier_b) == "A":
                extraits_b.setdefault(court.chemin, long)
        elif r.genre == "verifier":
            b_vid, a_vid = (va, vb) if ca == "B" else (vb, va)
            verifs_b.setdefault(b_vid.chemin, (a_vid, r.note))

    deja, seulement_b, a_verifier = [], [], []
    vus_b = set()
    for n, v in enumerate(videos):
        if camps[n] != "B":
            continue
        membres = groupes[familles.racine(n)]
        ref = _ref_a_dans_famille(videos, membres, camps)
        if ref is not None:
            d = comparer_a_ref(ctx, ref, v)
            cat = "copie exacte" if d.diff == "copie exacte" else (
                "peut-être coupée" if d.prudence == "peut-être coupée" else (
                    "extrait" if d.extrait else "doublon"))
            if d.prudence and d.prudence != "peut-être coupée":
                cat = d.prudence
            deja.append(d)
            vus_b.add(v.chemin)
            d.categorie_cmp = cat
            continue
        if v.chemin in extraits_b:
            ref = extraits_b[v.chemin]
            d = Doublon(v, ref, "", "extrait", extrait=True, gardiens=[ref])
            d.categorie_cmp = "extrait"
            deja.append(d)
            vus_b.add(v.chemin)
            continue
        if v.chemin in verifs_b:
            ref, note = verifs_b[v.chemin]
            d = Doublon(v, ref, "à vérifier", note or "à vérifier")
            d.categorie_cmp = "à vérifier"
            a_verifier.append(d)
            vus_b.add(v.chemin)
            continue
        seulement_b.append(v)

    lies_a = set()
    for r in relations:
        if camps[r.a] != camps[r.b]:
            if camps[r.a] == "A":
                lies_a.add(videos[r.a].chemin)
            if camps[r.b] == "A":
                lies_a.add(videos[r.b].chemin)
    seulement_a = []
    for n, v in enumerate(videos):
        if camps[n] != "A":
            continue
        membres = groupes[familles.racine(n)]
        if any(camps[m] == "B" for m in membres):
            continue
        if v.chemin in lies_a:
            continue
        seulement_a.append(v)

    videos_a = [v for v, c in zip(videos, camps) if c == "A"]
    videos_b = [v for v, c in zip(videos, camps) if c == "B"]

    def remap(sous: List[Video], camp: str) -> List[Relation]:
        index = {v.chemin: i for i, v in enumerate(sous)}
        out = []
        for r in relations:
            if camps[r.a] != camp or camps[r.b] != camp:
                continue
            ia, ib = index[videos[r.a].chemin], index[videos[r.b].chemin]
            a, b = ordre(sous, ia, ib)
            out.append(Relation(a, b, r.genre, r.note))
        return out

    internes_a, internes_b = remap(videos_a, "A"), remap(videos_b, "B")
    return dict(deja=deja, seulement_a=seulement_a, seulement_b=seulement_b, a_verifier=a_verifier,
                internes_a=internes_a, internes_b=internes_b, videos_a=videos_a, videos_b=videos_b,
                camps=camps, videos=videos)


def a_ranger_comparaison(ctx: Contexte, bilan: dict, internes: bool) -> List[Doublon]:
    a_ranger = [d for d in bilan["deja"] if est_a_ranger(d)]
    if internes and bilan["videos_b"] and bilan["internes_b"]:
        groupes_b = grouper(bilan["videos_b"], bilan["internes_b"])
        fiches_b = [[comparer_a_ref(ctx, bilan["videos_b"][g[0]], bilan["videos_b"][n])
                     for n in g[1:]] for g in groupes_b]
        internes_b = [d for copies in fiches_b for d in copies]
        deja_chemins = {d.video.chemin for d in a_ranger}
        for d in internes_b:
            if est_a_ranger(d) and d.video.chemin not in deja_chemins:
                a_ranger.append(d)
    return a_ranger
