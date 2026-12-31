"""Comparaison des empreintes : votes, confirmation, relations doublon / extrait / à vérifier."""

from __future__ import annotations

import os
import tempfile
import threading
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

from .cache import Cache
from .constantes import (
    BLOC_SON,
    COTE,
    ECART_HASH_MAX,
    ERREUR_SON_MAX,
    NB_DECALAGES,
    NB_REPERES,
    PANIER_MAX,
    PART_AJOUT,
    PART_IMAGE_MIN,
    PART_SON_MIN,
    PAS_SON,
    RESSEMBLANCE_AJOUT,
    RESSEMBLANCE_MIN,
    SEUIL_EXTRAIT,
    TAILLE_IMAGE,
)
from .contexte import Contexte, lancer
from .empreintes import reduire
from .modeles import Relation, Video
from .parallele import en_parallele

_UNIE = np.zeros(0, np.float64)


def ordre(videos, i: int, j: int) -> Tuple[int, int]:
    return (i, j) if (videos[i].duree, i) <= (videos[j].duree, j) else (j, i)


def _paires_par_panier(cles: np.ndarray, maxi: int = PANIER_MAX) -> Tuple[np.ndarray, np.ndarray]:
    vide = np.zeros(0, np.intp)
    if len(cles) < 2:
        return vide, vide
    ordre_ = np.argsort(cles, kind="stable")
    triees = cles[ordre_]
    debuts = np.flatnonzero(np.r_[True, triees[1:] != triees[:-1]])
    tailles = np.diff(np.r_[debuts, len(triees)])
    gauche, droite = [vide], [vide]
    for s in np.unique(tailles):
        if s < 2 or s > maxi:
            continue
        d = debuts[tailles == s][:, None]
        ti, tj = np.triu_indices(int(s), 1)
        gauche.append(ordre_[(d + ti).ravel()])
        droite.append(ordre_[(d + tj).ravel()])
    return np.concatenate(gauche), np.concatenate(droite)


def _rangs(videos: List[Video]) -> np.ndarray:
    tri = sorted(range(len(videos)), key=lambda n: (videos[n].duree, n))
    rang = np.empty(len(videos), np.int64)
    rang[tri] = np.arange(len(videos))
    return rang


def _orienter(rang: np.ndarray, n1, n2, d) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    premier = rang[n1] < rang[n2]
    return np.where(premier, n1, n2), np.where(premier, n2, n1), np.where(premier, d, -d)


def _compter(a: np.ndarray, b: np.ndarray, d: np.ndarray) -> Dict[Tuple[int, int], Counter]:
    votes: Dict[Tuple[int, int], Counter] = defaultdict(Counter)
    if not len(a):
        return votes
    a, b, d = (np.asarray(x, np.int64) for x in (a, b, d))
    n = int(max(a.max(), b.max())) + 1
    dmin = int(d.min())
    largeur_d = int(d.max()) - dmin + 1
    cles, nb = np.unique((a * n + b) * largeur_d + (d - dmin), return_counts=True)
    paire, dec = np.divmod(cles, largeur_d)
    pa, pb = np.divmod(paire, n)
    for x, y, z, c in zip(pa.tolist(), pb.tolist(), (dec + dmin).tolist(), nb.tolist()):
        votes[x, y][z] = c
    return votes


def votes_son(videos: List[Video]) -> Dict[Tuple[int, int], Counter]:
    total, garde = sum(len(v.son) for v in videos), 0
    while total >> garde > 3_000_000:
        garde += 1
    l_val: List[np.ndarray] = []
    l_num: List[np.ndarray] = []
    l_pos: List[np.ndarray] = []
    for n, v in enumerate(videos):
        s = np.asarray(v.son, np.uint32)
        if not len(s):
            continue
        retenir = np.ones(len(s), bool)
        retenir[1:] = s[1:] != s[:-1]
        if garde:
            melange = (s.astype(np.uint64) * np.uint64(2654435761)) & np.uint64(0xFFFFFFFF)
            retenir &= (melange >> np.uint64(32 - garde)) == 0
        pos = np.flatnonzero(retenir)
        l_val.append(s[pos])
        l_num.append(np.full(len(pos), n, np.int64))
        l_pos.append(pos.astype(np.int64))
    if not l_val:
        return defaultdict(Counter)
    valeurs, numeros, positions = np.concatenate(l_val), np.concatenate(l_num), np.concatenate(l_pos)
    i, j = _paires_par_panier(valeurs)
    autre = numeros[i] != numeros[j]
    i, j = i[autre], j[autre]
    return _compter(*_orienter(_rangs(videos), numeros[i], numeros[j], positions[j] - positions[i]))


def votes_image(videos: List[Video]) -> Dict[Tuple[int, int], Counter]:
    l_num: List[np.ndarray] = []
    l_t: List[np.ndarray] = []
    l_h: List[np.ndarray] = []
    for n, v in enumerate(videos):
        h = np.asarray(v.hashs, np.uint64)
        t = np.asarray(v.temps, np.float64)
        m = min(len(h), len(t))
        h, t = h[:m], t[:m]
        utile = h != 0
        l_num.append(np.full(int(utile.sum()), n, np.int64))
        l_t.append(t[utile])
        l_h.append(h[utile])
    if not l_num:
        return defaultdict(Counter)
    numeros, instants, hashs = np.concatenate(l_num), np.concatenate(l_t), np.concatenate(l_h)
    rang = _rangs(videos)
    bandes = [((hashs >> np.uint64(16 * b)) & np.uint64(0xFFFF)).astype(np.int64) for b in range(4)]
    tailles = []
    A, B, D = [], [], []
    for bande in range(4):
        valeurs, effectifs = np.unique(bandes[bande], return_counts=True)
        tailles.append((valeurs, effectifs))
        i, j = _paires_par_panier(bandes[bande])
        if not len(i):
            continue
        diff = hashs[i] ^ hashs[j]
        ok = (numeros[i] != numeros[j]) & (np.bitwise_count(diff) <= ECART_HASH_MAX)
        for b in range(bande):
            meme = ((diff >> np.uint64(16 * b)) & np.uint64(0xFFFF)) == 0
            vals, eff = tailles[b]
            comptee = eff[np.searchsorted(vals, bandes[b][i])] <= PANIER_MAX
            ok &= ~(meme & comptee)
        i, j = i[ok], j[ok]
        a, b_, d = _orienter(rang, numeros[i], numeros[j], instants[j] - instants[i])
        A.append(a)
        B.append(b_)
        D.append(np.rint(2 * d).astype(np.int64))
    if not A:
        return defaultdict(Counter)
    return _compter(np.concatenate(A), np.concatenate(B), np.concatenate(D))


def meilleurs_decalages(votes: Counter, minimum: int, ecart: int) -> List[int]:
    lisses = {d: votes[d] * 1.01 + votes.get(d - 1, 0) + votes.get(d + 1, 0) for d in votes}
    res: List[int] = []
    for d, n in sorted(lisses.items(), key=lambda x: (-x[1], abs(x[0]), x[0])):
        if n < minimum or len(res) == NB_DECALAGES:
            break
        if all(abs(d - r) > ecart for r in res):
            res.append(d)
    return res


def part_son(a: Video, b: Video, decalages: List[int]) -> Optional[float]:
    sa, sb = np.asarray(a.son, np.uint32), np.asarray(b.son, np.uint32)
    debuts = np.arange(0, len(sa) - BLOC_SON // 2 + 1, BLOC_SON)
    if not len(debuts):
        return None
    longueurs = np.minimum(debuts + BLOC_SON, len(sa)) - debuts
    cols = np.arange(BLOC_SON)
    dedans = cols[None, :] < longueurs[:, None]
    blocs = sa[np.minimum(debuts[:, None] + cols, len(sa) - 1)]
    tries = np.sort(blocs, axis=1)
    utiles = 1 + (tries[:, 1:] != tries[:, :-1]).sum(1) > 3
    nb_utiles = int(utiles.sum())
    if not (nb_utiles and nb_utiles * BLOC_SON * PAS_SON >= min(4, a.duree / 2)):
        return None
    seuil = ERREUR_SON_MAX * 32 * longueurs
    trouve = np.zeros(len(debuts), bool)
    for d in sorted({int(d) + e for d in decalages for e in (0, -1, 1)}):
        ok = utiles & ~trouve & (debuts + d >= 0) & (debuts + d + longueurs <= len(sb))
        lignes = np.flatnonzero(ok)
        if not len(lignes):
            continue
        x = blocs[lignes] ^ sb[np.minimum(debuts[lignes, None] + d + cols, len(sb) - 1)]
        erreurs = np.where(dedans[lignes], np.bitwise_count(x), 0).sum(1)
        trouve[lignes[erreurs <= seuil[lignes]]] = True
    return int(trouve.sum()) / nb_utiles


def utile(image: Optional[np.ndarray]) -> bool:
    return image is not None and len(image) > 0


def reperes(ctx: Contexte, v: Video, instants: List[float]) -> List[Optional[np.ndarray]]:
    with ctx.verrou:
        verrou = ctx.verrous_video.setdefault(v.chemin, threading.Lock())
    with verrou:
        return _extraire_reperes(ctx, v, instants)


def _extraire_reperes(ctx: Contexte, v: Video, instants: List[float]) -> List[Optional[np.ndarray]]:
    cles = [(v.chemin, round(max(t, 0), 2)) for t in instants]
    manquants = [c for c in dict.fromkeys(cles) if c not in ctx.reperes]
    if manquants:
        with tempfile.TemporaryDirectory(prefix="doublons_", ignore_cleanup_errors=True) as tmp:
            entrees, sorties = [], []
            for k, (_, t) in enumerate(manquants):
                entrees += ["-threads", "1", "-ss", f"{t:.2f}", "-i", str(v.chemin)]
                sorties += ["-map", f"{k}:V:0", "-frames:v", "1", "-vf",
                            f"scale={COTE}:{COTE}:flags=area,format=gray", "-f", "rawvideo",
                            os.path.join(tmp, f"{k}.raw")]
            lancer(ctx, ["ffmpeg", "-v", "error", "-y"] + entrees + sorties, 120)
            for k, cle in enumerate(manquants):
                try:
                    brut = Path(tmp, f"{k}.raw").read_bytes()
                except OSError:
                    brut = b""
                image = None
                if len(brut) >= TAILLE_IMAGE:
                    g = reduire(brut, v.bords, 16, 16)
                    image = g if float(((g - g.mean()) ** 2).sum()) > 256 * 4 ** 2 else _UNIE
                ctx.reperes[cle] = image
    return [ctx.reperes[c] for c in cles]


def correlation(a, b) -> float:
    a = np.asarray(a, np.float64)
    b = np.asarray(b, np.float64)
    a, b = a - a.mean(), b - b.mean()
    normes = float(np.sqrt(np.dot(a, a) * np.dot(b, b)))
    return float(np.dot(a, b)) / normes if normes else 0.0


def images_semblables(a, b) -> bool:
    a = np.asarray(a, np.float64)
    b = np.asarray(b, np.float64)
    if correlation(a, b) >= RESSEMBLANCE_MIN:
        return True
    ecarts = a - b
    milieu = np.sort(ecarts)[len(ecarts) // 2]
    gardes = np.argsort(np.abs(ecarts - milieu), kind="stable")[:int(len(a) * (1 - PART_AJOUT))]
    return correlation(a[gardes], b[gardes]) >= RESSEMBLANCE_AJOUT


def comparer_images(ctx: Contexte, a: Video, b: Video, decalages: List[float]) -> Tuple[bool, bool]:
    instants = [a.duree * (k + 0.5) / NB_REPERES for k in range(NB_REPERES)]
    images = [(t, ga) for t, ga in zip(instants, reperes(ctx, a, instants)) if utile(ga)]
    trouves: Dict[float, np.ndarray] = {}
    for d in decalages:
        restants = [(t, ga) for t, ga in images if t not in trouves and 0 <= t + d < b.duree]
        if not restants:
            continue
        for (t, ga), gb in zip(restants, reperes(ctx, b, [t + d for t, _ in restants])):
            if utile(gb) and images_semblables(ga, gb):
                trouves[t] = gb
    paires = [(ga, trouves.get(t)) for t, ga in images]
    communes = [(ga, gb) for ga, gb in paires if gb is not None]
    if len(paires) < 4 or len(communes) < PART_IMAGE_MIN * len(paires):
        return False, False
    n = len(communes)
    croisees = sum(images_semblables(communes[i][0], communes[(i + n // 2) % n][1]) for i in range(n))
    fixe = croisees > 0.6 * n
    return True, fixe


def meme_contenu(ctx: Contexte, a: Video, b: Video) -> bool:
    from .constantes import BLOC_LECTURE
    if a.taille != b.taille:
        return False
    cle = tuple(sorted([(str(a.chemin), a.mtime), (str(b.chemin), b.mtime)]))
    if cle in ctx.identiques:
        return ctx.identiques[cle]
    try:
        with open(a.chemin, "rb") as fa, open(b.chemin, "rb") as fb:
            while True:
                x, y = fa.read(BLOC_LECTURE), fb.read(BLOC_LECTURE)
                if x != y:
                    resultat = False
                    break
                if not x:
                    resultat = True
                    break
    except OSError:
        return False
    ctx.identiques[cle] = resultat
    return resultat


def confirmer(ctx: Contexte, videos, i: int, j: int, son: Counter, image: Counter) -> Optional[Relation]:
    a, b = videos[i], videos[j]
    if a.taille == b.taille and meme_contenu(ctx, a, b):
        return Relation(i, j, "doublon", "copie exacte")
    d_son = meilleurs_decalages(son, 3, 3)
    part = part_son(a, b, d_son)
    meme_son = bool(d_son) and part is not None and part >= PART_SON_MIN
    if meme_son:
        decalages = [d * PAS_SON for d in d_son]
    else:
        decalages = [d / 2 for d in meilleurs_decalages(image, 3, 1)]
        if b.duree - a.duree <= max(1.0, 0.01 * b.duree) and 0 not in decalages:
            decalages.append(0.0)
        if not decalages:
            return None
    meme_image, fixe = comparer_images(ctx, a, b, decalages)
    genre = "extrait" if a.duree < SEUIL_EXTRAIT * b.duree else "doublon"
    if meme_son:
        return Relation(i, j, genre) if meme_image else \
            Relation(i, j, "verifier", "même son, image différente ou non comparable")
    if not meme_image:
        return None
    if part is not None and b.a_du_son:
        return None if fixe else Relation(i, j, genre)
    if fixe:
        return Relation(i, j, "verifier", "même plan fixe, pas de son à comparer")
    return Relation(i, j, genre)


def note_son(ctx: Contexte, ref: Video, v: Video) -> str:
    if ref.a_du_son != v.a_du_son:
        return "sans son" if ref.a_du_son else "avec son"
    a, b = sorted((ref, v), key=lambda x: x.duree)
    decalages = meilleurs_decalages(votes_son([a, b]).get((0, 1), Counter()), 3, 3)
    part = part_son(a, b, decalages)
    return "son différent" if part is not None and part < PART_SON_MIN else ""


class Familles:
    def __init__(self, n: int):
        self.parent = list(range(n))

    def racine(self, x: int) -> int:
        while self.parent[x] != x:
            x = self.parent[x]
        return x

    def unir(self, a: int, b: int) -> None:
        self.parent[self.racine(a)] = self.racine(b)


def candidats_evidents(videos: List[Video]) -> set:
    candidats = set()
    premiers = [next((int(h) for h in v.hashs if h), None) for v in videos]
    tri = sorted(range(len(videos)), key=lambda n: (videos[n].duree, n))
    for k, i in enumerate(tri):
        if premiers[i] is None:
            continue
        for j in tri[k + 1:]:
            if videos[j].duree - videos[i].duree > max(1.0, 0.01 * videos[j].duree):
                break
            hi, hj = premiers[i], premiers[j]
            if hi is not None and hj is not None and (hi ^ hj).bit_count() <= ECART_HASH_MAX:
                candidats.add((i, j))
    par_taille: Dict[int, List[int]] = defaultdict(list)
    for n, v in enumerate(videos):
        par_taille[v.taille].append(n)
    for groupe in par_taille.values():
        for x, i in enumerate(groupe):
            for j in groupe[x + 1:]:
                if np.array_equal(videos[i].hashs, videos[j].hashs) and np.array_equal(videos[i].son, videos[j].son):
                    candidats.add(ordre(videos, i, j))
    return candidats


def comparer(ctx: Contexte, videos: List[Video]) -> Tuple[List[Relation], List[str]]:
    if len(videos) < 2:
        return [], []
    ctx.signaler("comparaison", 0, 1, message="votes des empreintes")
    son, image = votes_son(videos), votes_image(videos)
    candidats = {p for p, c in son.items() if meilleurs_decalages(c, 3, 3)}
    candidats |= {p for p, c in image.items() if meilleurs_decalages(c, 3, 1)}
    candidats |= candidats_evidents(videos)
    relations: List[Relation] = []
    familles = Familles(len(videos))
    vide: Counter = Counter()
    erreurs: List[str] = []

    def verifier(p: Tuple[int, int]) -> Optional[Relation]:
        i, j = p
        ri, rj = familles.racine(i), familles.racine(j)
        if ri == rj:
            return None
        if videos[i].duree < SEUIL_EXTRAIT * videos[j].duree and any(
                r.genre == "extrait" and {familles.racine(r.a), familles.racine(r.b)} == {ri, rj}
                for r in list(relations)):
            return None
        return confirmer(ctx, videos, i, j, son.get(p, vide), image.get(p, vide))

    def recevoir(_, r: Optional[Relation]) -> None:
        if r:
            relations.append(r)
            if r.genre == "doublon":
                familles.unir(r.a, r.b)

    def si_erreur(p: Tuple[int, int], exc: Exception):
        erreurs.append(f"{videos[p[0]].chemin.name} / {videos[p[1]].chemin.name} : {type(exc).__name__} {exc}")

    def force(p: Tuple[int, int]) -> int:
        return max([*son.get(p, vide).values(), *image.get(p, vide).values()], default=0)

    cache = Cache(ctx.dossier_cache)
    ctx.reperes.clear()
    ctx.verrous_video.clear()
    cache.lire_reperes(ctx, videos)
    connus = set(ctx.reperes)
    try:
        en_parallele(ctx, "verification", verifier, sorted(candidats, key=lambda p: (-force(p), p)),
                     recevoir, si_erreur=si_erreur)
    finally:
        cache.ecrire_reperes(ctx, videos, connus)
        cache.fermer()
    return relations, erreurs
