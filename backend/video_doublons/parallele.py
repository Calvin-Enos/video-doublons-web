"""Exécution parallèle annulable, sans affichage console."""

from __future__ import annotations

from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from typing import Callable, Optional

from .contexte import AnalyseAnnulee, Contexte


def en_parallele(
    ctx: Contexte,
    etape: str,
    fonction,
    elements: list,
    recevoir,
    si_erreur: Optional[Callable] = None,
) -> None:
    if not elements:
        ctx.signaler(etape, 0, 0)
        return
    ctx.verifier()

    def proteger(e):
        try:
            ctx.verifier()
            return fonction(e)
        except AnalyseAnnulee:
            raise
        except Exception as exc:
            if si_erreur is None or ctx.annulation.est_annulee():
                raise
            return si_erreur(e, exc)

    pool = ThreadPoolExecutor(max_workers=ctx.parallele)
    try:
        taches = {pool.submit(proteger, e): e for e in elements}
        restantes, faits = set(taches), 0
        ctx.signaler(etape, 0, len(elements))
        while restantes:
            ctx.verifier()
            finies, restantes = wait(restantes, timeout=0.15, return_when=FIRST_COMPLETED)
            for t in finies:
                resultat = t.result()
                recevoir(taches[t], resultat)
                faits += 1
                nom = ""
                element = taches[t]
                if hasattr(element, "chemin"):
                    nom = str(element.chemin)
                elif isinstance(element, tuple) and len(element) == 2:
                    nom = f"{element[0]} / {element[1]}"
                ctx.signaler(etape, faits, len(elements), nom)
    except BaseException:
        ctx.annulation.annuler()
        raise
    finally:
        pool.shutdown(wait=True, cancel_futures=True)
