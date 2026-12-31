from __future__ import annotations

from pathlib import Path

import pytest

from video_doublons import destination_libre

from .conftest import FFMPEG, preparer

pytestmark = pytest.mark.skipif(not FFMPEG, reason="ffmpeg absent")


def test_rangement_puis_annulation(moteur, tmp_path, sources):
    d = preparer(tmp_path, sources, {
        "A original.mp4": "A.mp4",
        "sous/A 240p.mkv": "A240.mkv",
    })
    resultat = moteur.analyser(d)
    assert resultat.a_ranger
    journal = moteur.ranger(resultat)
    assert journal.deplacements
    assert not journal.erreurs
    for dep in journal.deplacements:
        assert not Path(dep.source).exists()
        assert Path(dep.destination).is_file()
        assert "_doublons" in dep.destination
    assert (d / "A original.mp4").exists()
    assert not (d / "sous" / "A 240p.mkv").exists()
    retour = moteur.annuler(journal)
    assert not retour.erreurs
    assert (d / "A original.mp4").exists()
    assert (d / "sous" / "A 240p.mkv").exists()


def test_pas_d_ecrasement(moteur, tmp_path, sources):
    d = preparer(tmp_path, sources, {
        "A original.mp4": "A.mp4",
        "copie.mp4": "A.mp4",
    })
    dest = d / "_doublons"
    dest.mkdir()
    (dest / "copie.mp4").write_bytes(b"deja")
    (dest / "A original.mp4").write_bytes(b"deja-aussi")
    resultat = moteur.analyser(d)
    journal = moteur.ranger(resultat)
    assert journal.deplacements
    assert (dest / "A original.mp4").read_bytes() == b"deja-aussi"
    assert (dest / "A original (2).mp4").is_file()
    assert (d / "copie.mp4").exists()


def test_destination_libre_suffixe(tmp_path):
    dossier = tmp_path / "videos"
    dest = dossier / "_doublons"
    dest.mkdir(parents=True)
    src = dossier / "film.mp4"
    src.write_bytes(b"x")
    (dest / "film.mp4").write_bytes(b"y")
    prises = set()
    libre = destination_libre(src, dossier, dest, prises)
    assert libre.name == "film (2).mp4"


def test_comparaison_ne_range_que_b(moteur, tmp_path, sources):
    a, b = tmp_path / "A", tmp_path / "B"
    a.mkdir()
    b.mkdir()
    (a / "original.mp4").write_bytes((sources / "A.mp4").read_bytes())
    (b / "copie.mp4").write_bytes((sources / "A.mp4").read_bytes())
    bilan = moteur.comparer_dossiers(a, b)
    journal = moteur.ranger(bilan)
    assert (a / "original.mp4").exists()
    assert not (b / "copie.mp4").exists()
    assert any((b / "_doublons").rglob("copie.mp4"))
    assert not (a / "_doublons").exists()
    moteur.annuler(journal)
    assert (b / "copie.mp4").exists()
