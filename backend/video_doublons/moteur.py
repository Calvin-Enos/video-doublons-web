"""API publique du moteur : analyse, comparaison A/B, rangement, annulation."""

from __future__ import annotations

import os
import queue
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterator, List, Optional, Tuple, Union

from .cache import Cache, compter_empreintes, nettoyer_cache, vider_cache
from .classement import (
    a_ranger_comparaison,
    classer_comparaison,
    construire_bilan,
    exclure_si_imbrique,
)
from .comparaison import comparer
from .constantes import DOSSIER_DOUBLONS, EXT_VIDEOS, dossier_cache_defaut
from .contexte import Annulation, Contexte, outils_disponibles
from .empreintes import lire_et_analyser
from .modeles import (
    Progression,
    ResultatAnalyse,
    ResultatComparaison,
    Video,
    doublon_public,
    video_publique,
)
from .parallele import en_parallele
from .rangement import annuler_rangement, ranger as ranger_doublons

ProgressionCb = Optional[Callable[[Progression], None]]


def _est_sous(chemin: Path, dossier: Path) -> bool:
    try:
        chemin.resolve().relative_to(dossier.resolve())
        return True
    except (OSError, ValueError):
        return False


def lister(dossier: Path, erreurs: Optional[List[Tuple[Path, str]]] = None,
           exclure: Optional[List[Path]] = None) -> List[Path]:
    res = []
    exclus = []
    for p in exclure or []:
        try:
            exclus.append(p.resolve())
        except OSError:
            exclus.append(p)

    def signaler(e: OSError):
        if erreurs is not None:
            erreurs.append((Path(e.filename or dossier), f"dossier illisible ({e.strerror or e})"))

    def saute(p: Path) -> bool:
        try:
            r = p.resolve()
        except OSError:
            r = p
        return any(r == e or _est_sous(r, e) for e in exclus)

    for racine, dirs, fichiers in os.walk(dossier, onerror=signaler):
        dirs[:] = [d for d in dirs if d != DOSSIER_DOUBLONS and not saute(Path(racine) / d)]
        res += [Path(racine) / f for f in fichiers if os.path.splitext(f)[1].lower() in EXT_VIDEOS]
    return sorted(res)


@dataclass
class OptionsAnalyse:
    ssd: bool = False
    parallele: Optional[int] = None


class Moteur:
    """Point d'entrée pour FastAPI : cache configurable, progression, annulation."""

    def __init__(self, dossier_cache: Optional[Union[str, Path]] = None) -> None:
        self.dossier_cache = Path(dossier_cache) if dossier_cache else dossier_cache_defaut()

    def outils(self) -> dict:
        return outils_disponibles()

    def etat_cache(self) -> dict:
        return {
            "dossier": str(self.dossier_cache),
            "empreintes": compter_empreintes(self.dossier_cache),
        }

    def nettoyer_cache(self) -> dict:
        return nettoyer_cache(self.dossier_cache)

    def vider_cache(self) -> dict:
        return vider_cache(self.dossier_cache)

    def _contexte(self, options: Optional[OptionsAnalyse], annulation: Optional[Annulation],
                  progression: ProgressionCb) -> Contexte:
        options = options or OptionsAnalyse()
        return Contexte(
            dossier_cache=self.dossier_cache,
            ssd=options.ssd,
            parallele=options.parallele,
            annulation=annulation,
            progression=progression,
        )

    def analyser_empreintes(
        self,
        dossier: Path,
        ctx: Contexte,
        exclure: Optional[List[Path]] = None,
    ) -> Tuple[List[Video], List[Tuple[Path, str]], int]:
        videos: List[Video] = []
        illisibles: List[Tuple[Path, str]] = []
        a_lire: List[Video] = []
        ctx.signaler("recherche", 0, 1, str(dossier))
        fichiers = lister(dossier, illisibles, exclure)
        ctx.signaler("recherche", 1, 1, str(dossier), f"{len(fichiers)} vidéo(s)")
        cache = Cache(ctx.dossier_cache)
        try:
            for p in fichiers:
                ctx.verifier()
                try:
                    st = p.stat()
                except OSError as e:
                    illisibles.append((p, f"accès impossible ({e.strerror})"))
                    continue
                v = Video(p, st.st_size, st.st_mtime_ns)
                (videos if cache.lire(v) else a_lire).append(v)
            nb_cache = len(videos)

            def recevoir(v: Video, raison: str):
                if raison:
                    illisibles.append((v.chemin, raison))
                    return
                videos.append(v)
                if ctx.chromaprint:
                    cache.ecrire(v)
                else:
                    v.memo = str(v.chemin)

            en_parallele(ctx, "analyse", lambda v: lire_et_analyser(ctx, v), a_lire, recevoir,
                         si_erreur=lambda v, e: f"erreur inattendue ({type(e).__name__} : {e})")
        finally:
            cache.fermer()
        return sorted(videos, key=lambda v: str(v.chemin)), sorted(illisibles), nb_cache

    def analyser(
        self,
        dossier: Union[str, Path],
        options: Optional[OptionsAnalyse] = None,
        progression: ProgressionCb = None,
        annulation: Optional[Annulation] = None,
    ) -> ResultatAnalyse:
        dossier = Path(dossier).resolve()
        if not dossier.is_dir():
            raise FileNotFoundError(f"dossier introuvable : {dossier}")
        ctx = self._contexte(options, annulation, progression)
        debut = time.monotonic()
        videos, illisibles, nb_cache = self.analyser_empreintes(dossier, ctx)
        relations, _erreurs = comparer(ctx, videos) if videos else ([], [])
        bilan = construire_bilan(ctx, videos, relations) if videos else {
            "groupes": [], "doublons": [], "extraits": [], "a_verifier": [], "a_ranger": [],
        }
        resultat = ResultatAnalyse(
            dossier=str(dossier),
            videos=[video_publique(v) for v in videos],
            groupes=bilan["groupes"],
            doublons=[doublon_public(d) for d in bilan["doublons"] if not d.extrait],
            extraits=bilan["extraits"],
            a_verifier=bilan["a_verifier"],
            illisibles=[{"chemin": str(p), "raison": r} for p, r in illisibles],
            nb_cache=nb_cache,
            duree_secondes=time.monotonic() - debut,
            a_ranger=[doublon_public(d) for d in bilan["a_ranger"]],
            relations=[{"a": str(videos[r.a].chemin), "b": str(videos[r.b].chemin),
                        "genre": r.genre, "note": r.note} for r in relations],
        )
        resultat._videos = videos  # type: ignore[attr-defined]
        resultat._doublons = bilan["doublons"]  # type: ignore[attr-defined]
        resultat._relations = relations  # type: ignore[attr-defined]
        return resultat

    def comparer_dossiers(
        self,
        dossier_a: Union[str, Path],
        dossier_b: Union[str, Path],
        internes: bool = False,
        options: Optional[OptionsAnalyse] = None,
        progression: ProgressionCb = None,
        annulation: Optional[Annulation] = None,
    ) -> ResultatComparaison:
        dossier_a, dossier_b = Path(dossier_a).resolve(), Path(dossier_b).resolve()
        if not dossier_a.is_dir() or not dossier_b.is_dir():
            raise FileNotFoundError("dossier A ou B introuvable")
        if dossier_a == dossier_b:
            raise ValueError("les deux chemins désignent le même dossier")
        ctx = self._contexte(options, annulation, progression)
        debut = time.monotonic()
        videos_a, ill_a, cache_a = self.analyser_empreintes(
            dossier_a, ctx, exclure_si_imbrique(dossier_a, dossier_b))
        videos_b, ill_b, cache_b = self.analyser_empreintes(
            dossier_b, ctx, exclure_si_imbrique(dossier_b, dossier_a))
        videos = videos_a + videos_b
        relations, _ = comparer(ctx, videos) if len(videos) >= 2 else ([], [])
        bilan = classer_comparaison(ctx, videos, relations, dossier_a, dossier_b)
        a_ranger = a_ranger_comparaison(ctx, bilan, internes)
        internes_a = internes_b = None
        if internes:
            if bilan["videos_a"]:
                internes_a = construire_bilan(ctx, bilan["videos_a"], bilan["internes_a"])
                internes_a = _bilan_public(internes_a)
            if bilan["videos_b"]:
                internes_b = construire_bilan(ctx, bilan["videos_b"], bilan["internes_b"])
                internes_b = _bilan_public(internes_b)
        resultat = ResultatComparaison(
            dossier_a=str(dossier_a),
            dossier_b=str(dossier_b),
            internes=internes,
            deja=[doublon_public(d) for d in bilan["deja"]],
            seulement_a=[video_publique(v) for v in bilan["seulement_a"]],
            seulement_b=[video_publique(v) for v in bilan["seulement_b"]],
            a_verifier=[doublon_public(d) for d in bilan["a_verifier"]],
            internes_a=internes_a,
            internes_b=internes_b,
            a_ranger=[doublon_public(d) for d in a_ranger],
            illisibles_a=[{"chemin": str(p), "raison": r} for p, r in ill_a],
            illisibles_b=[{"chemin": str(p), "raison": r} for p, r in ill_b],
            nb_cache=cache_a + cache_b,
            duree_secondes=time.monotonic() - debut,
        )
        resultat._videos = videos  # type: ignore[attr-defined]
        resultat._a_ranger = a_ranger  # type: ignore[attr-defined]
        resultat._bilan = bilan  # type: ignore[attr-defined]
        return resultat

    def ranger(
        self,
        resultat: Union[ResultatAnalyse, ResultatComparaison],
        progression: ProgressionCb = None,
        annulation: Optional[Annulation] = None,
        chemins: Optional[List[str]] = None,
    ):
        ctx = self._contexte(None, annulation, progression)
        voulu = None
        if chemins is not None:
            voulu = set()
            for c in chemins:
                try:
                    voulu.add(str(Path(c).resolve()))
                except OSError:
                    voulu.add(str(c))
        if isinstance(resultat, ResultatComparaison):
            choisis = getattr(resultat, "_a_ranger", None)
            if choisis is None:
                raise ValueError("résultat de comparaison incomplet : relancer comparer_dossiers")
            if voulu is not None:
                choisis = [d for d in choisis if str(d.video.chemin.resolve()) in voulu]
            return ranger_doublons(choisis, Path(resultat.dossier_b), seulement_sous=Path(resultat.dossier_b),
                                   ctx=ctx, annulation=annulation)
        choisis = getattr(resultat, "_doublons", None)
        if choisis is None:
            raise ValueError("résultat d'analyse incomplet : relancer analyser")
        if voulu is not None:
            choisis = [d for d in choisis if str(d.video.chemin.resolve()) in voulu]
        return ranger_doublons(choisis, Path(resultat.dossier), ctx=ctx, annulation=annulation)

    def annuler(self, journal):
        return annuler_rangement(journal)

    def analyser_iter(
        self,
        dossier: Union[str, Path],
        options: Optional[OptionsAnalyse] = None,
        annulation: Optional[Annulation] = None,
    ) -> Iterator[Union[Progression, ResultatAnalyse]]:
        yield from _executer_iter(
            lambda progression, jeton: self.analyser(dossier, options, progression, jeton),
            annulation,
        )

    def comparer_dossiers_iter(
        self,
        dossier_a: Union[str, Path],
        dossier_b: Union[str, Path],
        internes: bool = False,
        options: Optional[OptionsAnalyse] = None,
        annulation: Optional[Annulation] = None,
    ) -> Iterator[Union[Progression, ResultatComparaison]]:
        yield from _executer_iter(
            lambda progression, jeton: self.comparer_dossiers(
                dossier_a, dossier_b, internes, options, progression, jeton),
            annulation,
        )


def _bilan_public(bilan: dict) -> dict:
    return {
        "groupes": bilan["groupes"],
        "doublons": [doublon_public(d) for d in bilan["doublons"] if not d.extrait],
        "extraits": bilan["extraits"],
        "a_verifier": bilan["a_verifier"],
        "a_ranger": [doublon_public(d) for d in bilan["a_ranger"]],
    }


def _executer_iter(travail, annulation: Optional[Annulation]):
    jeton = annulation or Annulation()
    file: queue.Queue = queue.Queue()
    sentinel = object()
    erreur: List[BaseException] = []
    resultat: List[object] = []

    def progression(p: Progression) -> None:
        file.put(p)

    def run() -> None:
        try:
            resultat.append(travail(progression, jeton))
        except BaseException as exc:
            erreur.append(exc)
        finally:
            file.put(sentinel)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    while True:
        item = file.get()
        if item is sentinel:
            break
        yield item
    thread.join()
    if erreur:
        raise erreur[0]
    yield resultat[0]
