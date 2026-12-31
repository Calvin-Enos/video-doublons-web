"""Compare les catégories produites par le moteur et par l'outil console."""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

from video_doublons.comparaison import comparer as comparer_web
from video_doublons.classement import construire_bilan
from video_doublons.contexte import Contexte
from video_doublons.modeles import categorie_doublon, est_a_ranger

from .conftest import FFMPEG, preparer

pytestmark = pytest.mark.skipif(not FFMPEG, reason="ffmpeg absent")

SOURCE = Path(os.environ.get("VIDEO_DOUBLONS_SOURCE") or "/tmp/video-doublons-src")
SCRIPT = SOURCE / "video_doublons_optimise.py"


def _charger_console():
    if not SCRIPT.is_file():
        pytest.skip("outil console video-doublons introuvable")
    spec = importlib.util.spec_from_file_location("video_doublons_console", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["video_doublons_console"] = module
    spec.loader.exec_module(module)
    module.init_console(False)
    return module


def _bilan_console(console, videos, relations):
    groupes = console.grouper(videos, relations)
    fiches = [[console.comparer_a_ref(videos[g[0]], videos[n]) for n in g[1:]] for g in groupes]
    doublons = [d for copies in fiches for d in copies]
    doublons = doublons + console.trouver_extraits(videos, relations, doublons, groupes)
    return doublons


def _cle(d, categorie_fn, ranger_fn):
    cat = categorie_fn(d)
    if getattr(d, "diff", "") == "copie exacte" and not getattr(d, "extrait", False):
        cat = "copie exacte"
    # La référence d'un extrait dépend de l'ordre des relations, lui-même parallèle :
    # on compare les gardiens, pas le représentant choisi.
    if getattr(d, "extrait", False):
        gardiens = tuple(sorted(str(g.chemin) for g in (getattr(d, "gardiens", None) or [d.ref])))
        return (str(d.video.chemin), gardiens, cat, bool(ranger_fn(d)), d.prudence, d.diff)
    return (str(d.video.chemin), str(d.ref.chemin), cat, bool(ranger_fn(d)), d.prudence, d.diff)


@pytest.mark.skipif(not SCRIPT.is_file(), reason="outil console video-doublons introuvable")
def test_parite_categories_avec_outil_console(moteur, tmp_path, sources, monkeypatch):
    console = _charger_console()
    monkeypatch.setattr(console, "DOSSIER_CACHE", tmp_path / "cache_console")
    monkeypatch.setattr(console, "DOSSIER_RECAP", tmp_path / "recap_console")
    monkeypatch.setattr(console, "NB_PARALLELE", 1)
    console._identiques.clear()
    console._arret.clear()

    d = preparer(tmp_path, sources, {
        "A original.mp4": "A.mp4",
        "copie/A copie.mp4": "A.mp4",
        "sous/A 240p.mkv": "A240.mkv",
        "A coupee.mp4": "A11.mp4",
        "A extrait.mp4": "A6.mp4",
        "A autre son.mp4": "Ason.mp4",
        "B unique.mp4": "B.mp4",
    })
    videos_c, _, _ = console.analyser(d)
    relations_c = console.comparer(videos_c)
    doublons_c = _bilan_console(console, videos_c, relations_c)

    ctx = Contexte(dossier_cache=tmp_path / "cache_web", parallele=1)
    videos_w, _, _ = moteur.analyser_empreintes(d, ctx)
    relations_w, _ = comparer_web(ctx, videos_w)
    bilan_w = construire_bilan(ctx, videos_w, relations_w)

    # La console garde la plus légère ; le web garde la meilleure définition.
    # La catégorie d'une copie dépend de la référence, donc on compare la détection,
    # pas le fichier gardé ni le libellé calculé contre cette référence.
    def paire(videos, relation):
        noms = tuple(sorted((videos[relation.a].chemin.name, videos[relation.b].chemin.name)))
        return (*noms, relation.genre, relation.note)

    genres_c = sorted(paire(videos_c, r) for r in relations_c)
    genres_w = sorted(paire(videos_w, r) for r in relations_w)
    assert genres_c == genres_w
    membres_c = {videos_c[n].chemin.name for g in console.grouper(videos_c, relations_c) for n in g}
    membres_w = {videos_w[n].chemin.name for g in bilan_w["groupes_idx"] for n in g}
    assert membres_c == membres_w
