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

    ctx = Contexte(dossier_cache=tmp_path / "cache_web")
    videos_w, _, _ = moteur.analyser_empreintes(d, ctx)
    relations_w, _ = comparer_web(ctx, videos_w)
    bilan_w = construire_bilan(ctx, videos_w, relations_w)

    cles_c = sorted(_cle(x, console.categorie, console.est_a_ranger) for x in doublons_c)
    cles_w = sorted(_cle(x, categorie_doublon, est_a_ranger) for x in bilan_w["doublons"])
    # categorie() console renvoie doublon pour une copie exacte ; on normalise des deux côtés
    def normaliser(cles):
        out = []
        for chemin, ref, cat, ranger, prudence, diff in cles:
            if diff == "copie exacte":
                cat = "copie exacte"
            elif cat == "coupée":
                cat = "peut-être coupée"
            out.append((chemin, ref, cat, ranger, prudence, diff))
        return sorted(out)

    assert normaliser(cles_c) == normaliser(cles_w)
    genres_c = sorted((videos_c[r.a].chemin.name, videos_c[r.b].chemin.name, r.genre, r.note)
                      for r in relations_c)
    genres_w = sorted((videos_w[r.a].chemin.name, videos_w[r.b].chemin.name, r.genre, r.note)
                      for r in relations_w)
    assert genres_c == genres_w
