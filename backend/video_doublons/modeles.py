"""Objets internes et résultats publics, sérialisables en JSON."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from .constantes import COTE


def _variete_son(son: np.ndarray) -> int:
    return len(np.unique(son))


@dataclass(eq=False)
class Video:
    chemin: Path
    taille: int
    mtime: int
    duree: float = 0.0
    largeur: int = 0
    hauteur: int = 0
    codec: str = "?"
    bords: Tuple[int, int, int, int] = (0, COTE, 0, COTE)
    son: np.ndarray = field(default_factory=lambda: np.zeros(0, np.uint32), repr=False)
    temps: np.ndarray = field(default_factory=lambda: np.zeros(0, np.float64), repr=False)
    hashs: np.ndarray = field(default_factory=lambda: np.zeros(0, np.uint64), repr=False)

    memo: str = ""
    secondes: float = 0.0
    _son_vu: Optional[np.ndarray] = field(default=None, repr=False)
    _son_ok: bool = field(default=False, repr=False)

    @property
    def a_du_son(self) -> bool:
        if self._son_vu is not self.son:
            self._son_ok = _variete_son(self.son) > 3
            self._son_vu = self.son
        return self._son_ok

    @property
    def debit(self) -> float:
        return self.taille / self.duree if self.duree else 0.0


@dataclass
class Relation:
    a: int
    b: int
    genre: str
    note: str = ""


@dataclass
class Doublon:
    video: Video
    ref: Video
    prudence: str = ""
    diff: str = ""
    range_ici: Optional[Path] = None
    extrait: bool = False
    protege: str = ""
    gardiens: List[Video] = field(default_factory=list)
    categorie_cmp: str = ""


def formater_duree(secondes: float) -> str:
    s = round(secondes)
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}"


def categorie_doublon(d: Doublon) -> str:
    if d.categorie_cmp:
        return d.categorie_cmp
    if d.extrait:
        return "extrait"
    if d.diff == "copie exacte":
        return "copie exacte"
    return "peut-être coupée" if d.prudence == "peut-être coupée" else "doublon"


def est_a_ranger(d: Doublon) -> bool:
    if d.extrait:
        return not d.protege
    return not d.prudence or d.prudence == "peut-être coupée"


def video_publique(v: Video) -> Dict[str, Any]:
    return {
        "chemin": str(v.chemin),
        "nom": v.chemin.name,
        "taille": v.taille,
        "mtime": v.mtime,
        "duree": v.duree,
        "largeur": v.largeur,
        "hauteur": v.hauteur,
        "codec": v.codec,
        "a_du_son": v.a_du_son,
        "debit": v.debit,
    }


def doublon_public(d: Doublon) -> Dict[str, Any]:
    return {
        "video": video_publique(d.video),
        "reference": video_publique(d.ref),
        "categorie": categorie_doublon(d),
        "prudence": d.prudence,
        "diff": d.diff,
        "a_ranger": est_a_ranger(d),
        "extrait": d.extrait,
        "protege": d.protege,
        "gardiens": [video_publique(g) for g in d.gardiens],
        "range_ici": str(d.range_ici) if d.range_ici else None,
    }


@dataclass
class Progression:
    etape: str
    actuel: int
    total: int
    fichier: str = ""
    message: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "etape": self.etape,
            "actuel": self.actuel,
            "total": self.total,
            "fichier": self.fichier,
            "message": self.message,
            "pourcent": (100.0 * self.actuel / self.total) if self.total else 100.0,
        }


@dataclass
class Illisible:
    chemin: str
    raison: str

    def to_dict(self) -> Dict[str, str]:
        return {"chemin": self.chemin, "raison": self.raison}


@dataclass
class ResultatAnalyse:
    dossier: str
    videos: List[Dict[str, Any]]
    groupes: List[Dict[str, Any]]
    doublons: List[Dict[str, Any]]
    extraits: List[Dict[str, Any]]
    a_verifier: List[Dict[str, Any]]
    illisibles: List[Dict[str, str]]
    nb_cache: int
    duree_secondes: float
    a_ranger: List[Dict[str, Any]]
    relations: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": "analyse",
            "dossier": self.dossier,
            "videos": self.videos,
            "groupes": self.groupes,
            "doublons": self.doublons,
            "extraits": self.extraits,
            "a_verifier": self.a_verifier,
            "illisibles": self.illisibles,
            "nb_cache": self.nb_cache,
            "duree_secondes": self.duree_secondes,
            "a_ranger": self.a_ranger,
            "relations": self.relations,
        }


@dataclass
class ResultatComparaison:
    dossier_a: str
    dossier_b: str
    internes: bool
    deja: List[Dict[str, Any]]
    seulement_a: List[Dict[str, Any]]
    seulement_b: List[Dict[str, Any]]
    a_verifier: List[Dict[str, Any]]
    internes_a: Optional[Dict[str, Any]]
    internes_b: Optional[Dict[str, Any]]
    a_ranger: List[Dict[str, Any]]
    illisibles_a: List[Dict[str, str]]
    illisibles_b: List[Dict[str, str]]
    nb_cache: int
    duree_secondes: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": "comparaison",
            "dossier_a": self.dossier_a,
            "dossier_b": self.dossier_b,
            "internes": self.internes,
            "deja": self.deja,
            "seulement_a": self.seulement_a,
            "seulement_b": self.seulement_b,
            "a_verifier": self.a_verifier,
            "internes_a": self.internes_a,
            "internes_b": self.internes_b,
            "a_ranger": self.a_ranger,
            "illisibles_a": self.illisibles_a,
            "illisibles_b": self.illisibles_b,
            "nb_cache": self.nb_cache,
            "duree_secondes": self.duree_secondes,
        }


@dataclass
class Deplacement:
    source: str
    destination: str
    taille: int
    categorie: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source": self.source,
            "destination": self.destination,
            "taille": self.taille,
            "categorie": self.categorie,
        }


@dataclass
class JournalRangement:
    dossier: str
    destination: str
    deplacements: List[Deplacement]
    erreurs: List[str]
    octets: int
    interrompu: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "dossier": self.dossier,
            "destination": self.destination,
            "deplacements": [d.to_dict() for d in self.deplacements],
            "erreurs": list(self.erreurs),
            "octets": self.octets,
            "interrompu": self.interrompu,
            "nb": len(self.deplacements),
        }
