"""Déplacement sûr dans _doublons, sans écrasement, et annulation."""

from __future__ import annotations

import errno
import os
import shutil
from pathlib import Path
from typing import Iterable, List, Optional, Sequence

from .constantes import DOSSIER_DOUBLONS
from .contexte import AnalyseAnnulee, Annulation, Contexte
from .modeles import (
    Deplacement,
    Doublon,
    JournalRangement,
    categorie_doublon,
    est_a_ranger,
)


def _copier_puis_effacer(src: Path, dst: Path) -> None:
    partiel = dst.with_name(dst.name + ".partiel")
    try:
        shutil.copy2(src, partiel)
        if partiel.stat().st_size != src.stat().st_size:
            raise OSError(errno.EIO, "copie incomplète")
        os.rename(partiel, dst)
    except BaseException:
        partiel.unlink(missing_ok=True)
        raise
    try:
        os.unlink(src)
    except OSError:
        dst.unlink(missing_ok=True)
        raise


def deplacer_fichier(src: Path, dst: Path) -> None:
    if dst.exists():
        raise FileExistsError(errno.EEXIST, "la destination existe déjà")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        try:
            os.link(src, dst, follow_symlinks=False)
        except FileExistsError:
            raise
        except OSError as e:
            if e.errno == errno.EXDEV:
                return _copier_puis_effacer(src, dst)
        else:
            try:
                os.unlink(src)
            except OSError:
                dst.unlink(missing_ok=True)
                raise
            return
    try:
        os.rename(src, dst)
        return
    except OSError as e:
        if e.errno != errno.EXDEV and getattr(e, "winerror", None) != 17:
            raise
    _copier_puis_effacer(src, dst)


def destination_prevue(chemin: Path, dossier: Path, destination: Path) -> Path:
    """Même arborescence relative sous _doublons, sans suffixe."""
    try:
        return destination / chemin.resolve().relative_to(dossier.resolve())
    except ValueError:
        return destination / chemin.name


def destination_libre(chemin: Path, dossier: Path, destination: Path, prises: set) -> Path:
    base = destination_prevue(chemin, dossier, destination)
    dst, k = base, 2
    while str(dst).lower() in prises or dst.exists():
        dst = base.with_name(f"{base.stem} ({k}){base.suffix}")
        k += 1
    prises.add(str(dst).lower())
    return dst


def conflit_destination(chemin: Path, dossier: Path, destination: Path, prises: set) -> str:
    prevue = destination_prevue(chemin, dossier, destination)
    if prevue.exists() or str(prevue).lower() in prises:
        return str(prevue)
    return ""


def _trier_pour_deplacement(choisis: List[Doublon]) -> List[Doublon]:
    references = {d.ref.chemin for d in choisis} | {g.chemin for d in choisis for g in d.gardiens}
    return sorted(choisis, key=lambda d: (d.video.chemin in references, d.video.duree))


def deplacer(
    choisis: List[Doublon],
    dossier: Path,
    destination: Path,
    ctx: Optional[Contexte] = None,
    annulation: Optional[Annulation] = None,
) -> JournalRangement:
    destination.mkdir(parents=True, exist_ok=True)
    n, octets = 0, 0
    erreurs: List[str] = []
    deplacements: List[Deplacement] = []
    prises: set = set()
    jeton = annulation or (ctx.annulation if ctx else None)
    try:
        for i, d in enumerate(choisis):
            if jeton and jeton.est_annulee():
                raise AnalyseAnnulee("rangement annulé")
            if ctx:
                ctx.signaler("rangement", i, len(choisis), str(d.video.chemin))
            src = d.video.chemin
            try:
                st = src.stat()
                if (st.st_size, st.st_mtime_ns) != (d.video.taille, d.video.mtime):
                    raise OSError(errno.EBUSY, "modifié depuis l'analyse")
                if d.extrait:
                    if not any(g.chemin.is_file() for g in (d.gardiens or [d.ref])):
                        raise OSError(errno.ENOENT, "la vidéo complète a disparu, l'extrait reste en place")
                elif not d.ref.chemin.is_file():
                    raise OSError(errno.ENOENT, "la version gardée a disparu, il reste en place")
                dst = destination_libre(src, dossier, destination, prises)
                deplacer_fichier(src, dst)
                d.range_ici = dst
                n, octets = n + 1, octets + d.video.taille
                deplacements.append(Deplacement(str(src), str(dst), d.video.taille, categorie_doublon(d)))
            except OSError as e:
                erreurs.append(f"{src.name} : {e.strerror or e}".replace("★", "gardée"))
        if ctx:
            ctx.signaler("rangement", len(choisis), len(choisis))
    except AnalyseAnnulee:
        return JournalRangement(str(dossier), str(destination), deplacements, erreurs, octets, True)
    return JournalRangement(str(dossier), str(destination), deplacements, erreurs, octets, False)


def ranger(
    doublons: Sequence[Doublon],
    dossier: Path,
    destination: Optional[Path] = None,
    seulement_sous: Optional[Path] = None,
    ctx: Optional[Contexte] = None,
    annulation: Optional[Annulation] = None,
) -> JournalRangement:
    dossier = Path(dossier)
    destination = Path(destination) if destination else dossier / DOSSIER_DOUBLONS
    choisis = [d for d in doublons if est_a_ranger(d)]
    if seulement_sous is not None:
        racine = Path(seulement_sous).resolve()
        choisis = [d for d in choisis if _sous(d.video.chemin, racine)]
    choisis = _trier_pour_deplacement(choisis)
    return deplacer(choisis, dossier, destination, ctx=ctx, annulation=annulation)


def _sous(chemin: Path, dossier: Path) -> bool:
    try:
        chemin.resolve().relative_to(dossier.resolve())
        return True
    except (OSError, ValueError):
        return False


def annuler_rangement(journal: JournalRangement) -> JournalRangement:
    """Remet chaque fichier déplacé à son emplacement d'origine, sans écrasement."""
    erreurs: List[str] = []
    restaures: List[Deplacement] = []
    octets = 0
    for dep in reversed(journal.deplacements):
        src, dst = Path(dep.destination), Path(dep.source)
        try:
            if not src.is_file():
                raise OSError(errno.ENOENT, "fichier rangé introuvable")
            if dst.exists():
                raise FileExistsError(errno.EEXIST, "l'emplacement d'origine est déjà occupé")
            dst.parent.mkdir(parents=True, exist_ok=True)
            deplacer_fichier(src, dst)
            restaures.append(Deplacement(str(src), str(dst), dep.taille, dep.categorie))
            octets += dep.taille
        except OSError as e:
            erreurs.append(f"{src.name} : {e.strerror or e}")
    return JournalRangement(journal.dossier, journal.destination, restaures, erreurs, octets, False)


def depuis_dicts(elements: Iterable[dict], videos_par_chemin: dict) -> List[Doublon]:
    """Reconstruit des Doublon à partir d'un résultat JSON et des Video déjà chargées."""
    out = []
    for item in elements:
        video = videos_par_chemin[item["video"]["chemin"]]
        ref = videos_par_chemin[item["reference"]["chemin"]]
        gardiens = [videos_par_chemin[g["chemin"]] for g in item.get("gardiens") or []
                    if g["chemin"] in videos_par_chemin]
        d = Doublon(
            video, ref,
            prudence=item.get("prudence") or "",
            diff=item.get("diff") or "",
            extrait=bool(item.get("extrait")),
            protege=item.get("protege") or "",
            gardiens=gardiens,
            categorie_cmp=item.get("categorie") or "",
        )
        out.append(d)
    return out
