"""Modèles Pydantic de l'API, décrits en français pour OpenAPI."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class CheminLisible(BaseModel):
    chemin: str = Field(description="Chemin absolu résolu")
    dossier: str = Field(description="Dossier parent")
    nom: str = Field(description="Nom du fichier ou du dossier")


class DemandeAnalyse(BaseModel):
    dossier: str = Field(description="Dossier à analyser, sous une racine autorisée")
    ssd: bool = Field(default=False, description="Ignoré : le parallélisme est choisi automatiquement")


class DemandeComparaison(BaseModel):
    dossier_a: str = Field(description="Dossier A, référence, jamais modifié")
    dossier_b: str = Field(description="Dossier B, contrôlé par rapport à A")
    internes: bool = Field(default=False, description="Chercher aussi les doublons internes à A et à B")
    ssd: bool = Field(default=False, description="Ignoré : le parallélisme est choisi automatiquement")


class DemandeRangement(BaseModel):
    confirmer: bool = Field(
        default=False,
        description="false : simulation, aucun fichier déplacé. true : exécuter le rangement.",
    )
    chemins: Optional[List[str]] = Field(
        default=None,
        description="Si fourni, ne ranger que ces chemins parmi les candidats.",
    )
    conserves: Optional[List[str]] = Field(
        default=None,
        description="Chemins à conserver dans leur groupe. Par défaut, la référence de chaque groupe.",
    )


class JobResume(BaseModel):
    id: str
    type: Literal["analyse", "comparaison"]
    statut: Literal["en_attente", "en_cours", "termine", "annule", "erreur"]
    dossier: Optional[str] = None
    dossier_a: Optional[str] = None
    dossier_b: Optional[str] = None
    erreur: Optional[str] = None
    progression: Optional[Dict[str, Any]] = None


class Page(BaseModel):
    elements: List[Any]
    page: int
    taille: int
    total: int
    pages: int


class Stats(BaseModel):
    nb_videos: int
    nb_groupes: int
    nb_a_ranger: int
    espace_recuperable: int
    par_categorie: Dict[str, int]
    nb_illisibles: int = 0
