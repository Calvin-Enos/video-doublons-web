from __future__ import annotations

import pytest

from video_doublons import Moteur

from .conftest import FFMPEG, preparer

pytestmark = pytest.mark.skipif(not FFMPEG, reason="ffmpeg absent")


def test_cache_idempotent(tmp_path, sources):
    cache = tmp_path / "cache"
    moteur = Moteur(dossier_cache=cache)
    d = preparer(tmp_path, sources, {
        "A original.mp4": "A.mp4",
        "copie.mp4": "A.mp4",
        "B unique.mp4": "B.mp4",
    })
    premier = moteur.analyser(d)
    assert premier.nb_cache == 0
    second = moteur.analyser(d)
    assert second.nb_cache == len(second.videos) == 3
    assert [v["chemin"] for v in premier.videos] == [v["chemin"] for v in second.videos]
    assert {(x["video"]["chemin"], x["categorie"], x["reference"]["chemin"]) for x in premier.a_ranger} == \
           {(x["video"]["chemin"], x["categorie"], x["reference"]["chemin"]) for x in second.a_ranger}


def test_renommage_reconnu_par_taille_et_date(tmp_path, sources):
    cache = tmp_path / "cache"
    moteur = Moteur(dossier_cache=cache)
    d = preparer(tmp_path, sources, {"A original.mp4": "A.mp4", "B unique.mp4": "B.mp4"})
    moteur.analyser(d)
    (d / "A original.mp4").rename(d / "A renomme.mp4")
    second = moteur.analyser(d)
    assert second.nb_cache == 2
    assert {v["nom"] for v in second.videos} == {"A renomme.mp4", "B unique.mp4"}


def test_vider_et_nettoyer_cache(tmp_path, sources):
    cache = tmp_path / "cache"
    moteur = Moteur(dossier_cache=cache)
    d = preparer(tmp_path, sources, {"A original.mp4": "A.mp4"})
    moteur.analyser(d)
    assert moteur.etat_cache()["empreintes"] == 1
    (d / "A original.mp4").unlink()
    bilan = moteur.nettoyer_cache()
    assert bilan["supprimees"] == 1
    autre = tmp_path / "bis"
    autre.mkdir()
    moteur.analyser(preparer(autre, sources, {"B unique.mp4": "B.mp4"}))
    vide = moteur.vider_cache()
    assert vide["empreintes"] >= 1
    assert moteur.etat_cache()["empreintes"] == 0
