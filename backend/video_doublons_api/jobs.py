"""File de jobs en mémoire : analyse, comparaison, progression, annulation."""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from video_doublons import AnalyseAnnulee, Annulation, Moteur, OptionsAnalyse
from video_doublons.modeles import JournalRangement, Progression, ResultatAnalyse, ResultatComparaison

from .miniatures import CacheMedias, videos_du_resultat


@dataclass
class Job:
    id: str
    type: str
    statut: str = "en_attente"
    dossier: Optional[str] = None
    dossier_a: Optional[str] = None
    dossier_b: Optional[str] = None
    internes: bool = False
    ssd: bool = False
    erreur: Optional[str] = None
    progression: Optional[Dict[str, Any]] = None
    evenements: List[Dict[str, Any]] = field(default_factory=list)
    resultat: Optional[ResultatAnalyse | ResultatComparaison] = None
    journal: Optional[JournalRangement] = None
    annulation: Annulation = field(default_factory=Annulation)
    _condition: threading.Condition = field(default_factory=threading.Condition)

    def publier(self, evenement: Dict[str, Any]) -> None:
        with self._condition:
            self.evenements.append(evenement)
            if evenement.get("type") == "progression":
                self.progression = evenement.get("donnees")
            self._condition.notify_all()

    def resume(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "type": self.type,
            "statut": self.statut,
            "dossier": self.dossier,
            "dossier_a": self.dossier_a,
            "dossier_b": self.dossier_b,
            "erreur": self.erreur,
            "progression": self.progression,
        }


class MagasinJobs:
    def __init__(self, moteur: Moteur, cache_medias: Optional[CacheMedias] = None,
                 parallele_miniatures: int = 2) -> None:
        self.moteur = moteur
        self.cache_medias = cache_medias
        self.parallele_miniatures = parallele_miniatures
        self._jobs: Dict[str, Job] = {}
        self._verrou = threading.Lock()

    def creer_analyse(self, dossier: str, ssd: bool) -> Job:
        job = Job(id=uuid.uuid4().hex, type="analyse", dossier=dossier, ssd=ssd)
        self._enregistrer(job)
        self._lancer(job, lambda: self._executer_analyse(job))
        return job

    def creer_comparaison(self, dossier_a: str, dossier_b: str, internes: bool, ssd: bool) -> Job:
        job = Job(id=uuid.uuid4().hex, type="comparaison", dossier_a=dossier_a,
                  dossier_b=dossier_b, internes=internes, ssd=ssd)
        self._enregistrer(job)
        self._lancer(job, lambda: self._executer_comparaison(job))
        return job

    def obtenir(self, job_id: str) -> Optional[Job]:
        with self._verrou:
            return self._jobs.get(job_id)

    def lister(self) -> List[Job]:
        with self._verrou:
            return list(self._jobs.values())

    def annuler(self, job: Job) -> Job:
        job.annulation.annuler()
        if job.statut in ("en_attente", "en_cours"):
            job.statut = "annule"
            job.publier({"type": "statut", "donnees": {"statut": "annule"}})
        return job

    def _enregistrer(self, job: Job) -> None:
        with self._verrou:
            self._jobs[job.id] = job

    def _lancer(self, job: Job, travail: Callable[[], None]) -> None:
        thread = threading.Thread(target=travail, daemon=True, name=f"job-{job.id[:8]}")
        thread.start()

    def _executer_analyse(self, job: Job) -> None:
        self._executer(job, lambda progression: self.moteur.analyser(
            job.dossier, OptionsAnalyse(ssd=False), progression, job.annulation))

    def _executer_comparaison(self, job: Job) -> None:
        self._executer(job, lambda progression: self.moteur.comparer_dossiers(
            job.dossier_a, job.dossier_b, job.internes, OptionsAnalyse(ssd=False),
            progression, job.annulation))

    def _executer(self, job: Job, travail) -> None:
        job.statut = "en_cours"
        job.publier({"type": "statut", "donnees": {"statut": "en_cours"}})

        debut = __import__("time").monotonic()

        def progression(p: Progression) -> None:
            donnees = p.to_dict()
            ecoule = max(__import__("time").monotonic() - debut, 0.001)
            if p.actuel > 0 and p.total > p.actuel:
                donnees["reste_secondes"] = round(ecoule / p.actuel * (p.total - p.actuel), 1)
            else:
                donnees["reste_secondes"] = 0
            job.publier({"type": "progression", "donnees": donnees})

        try:
            job.resultat = travail(progression)
            if job.annulation.est_annulee():
                job.statut = "annule"
                job.publier({"type": "statut", "donnees": {"statut": "annule"}})
                return
            self._generer_miniatures(job)
            if job.annulation.est_annulee():
                job.statut = "annule"
                job.publier({"type": "statut", "donnees": {"statut": "annule"}})
                return
            job.statut = "termine"
            job.publier({"type": "statut", "donnees": {"statut": "termine"}})
            self._sauver(job)
        except AnalyseAnnulee:
            job.statut = "annule"
            job.publier({"type": "statut", "donnees": {"statut": "annule"}})
        except Exception as exc:
            job.statut = "erreur"
            job.erreur = str(exc)
            job.publier({"type": "statut", "donnees": {"statut": "erreur", "erreur": job.erreur}})

    def _generer_miniatures(self, job: Job) -> None:
        if not self.cache_medias or job.resultat is None:
            return
        videos = videos_du_resultat(job.resultat)

        def progression(actuel: int, total: int, fichier: str) -> None:
            job.publier({"type": "progression", "donnees": {
                "etape": "miniatures",
                "actuel": actuel,
                "total": total,
                "fichier": fichier,
                "message": "",
                "pourcent": (100.0 * actuel / total) if total else 100.0,
            }})

        self.cache_medias.generer_lot(
            videos,
            parallele=self.parallele_miniatures,
            progression=progression,
            annule=job.annulation.est_annulee,
        )

    def _sauver(self, job: Job) -> None:
        if job.resultat is None:
            return
        dossier = self.moteur.dossier_cache
        dossier.mkdir(parents=True, exist_ok=True)
        (dossier / "derniere-analyse.json").write_text(
            __import__("json").dumps({"id": job.id, "resultat": job.resultat.to_dict()}, ensure_ascii=False),
            encoding="utf-8",
        )
