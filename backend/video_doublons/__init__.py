"""Moteur de détection de vidéos en double, sans interface console."""

from .cache import nettoyer_cache, vider_cache
from .constantes import DOSSIER_DOUBLONS, EXT_VIDEOS, VERSION_EMPREINTE, dossier_cache_defaut
from .contexte import AnalyseAnnulee, Annulation, outils_disponibles
from .modeles import (
    Deplacement,
    JournalRangement,
    Progression,
    ResultatAnalyse,
    ResultatComparaison,
)
from .moteur import Moteur, OptionsAnalyse, lister
from .rangement import annuler_rangement, deplacer_fichier, destination_libre, destination_prevue

__all__ = [
    "AnalyseAnnulee",
    "Annulation",
    "DOSSIER_DOUBLONS",
    "Deplacement",
    "EXT_VIDEOS",
    "JournalRangement",
    "Moteur",
    "OptionsAnalyse",
    "Progression",
    "ResultatAnalyse",
    "ResultatComparaison",
    "VERSION_EMPREINTE",
    "annuler_rangement",
    "deplacer_fichier",
    "destination_libre",
    "destination_prevue",
    "dossier_cache_defaut",
    "lister",
    "nettoyer_cache",
    "outils_disponibles",
    "vider_cache",
]

__version__ = "0.1.0"
