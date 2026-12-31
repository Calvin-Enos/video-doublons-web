from __future__ import annotations

import json

import pytest

from .conftest import FFMPEG, preparer

pytestmark = pytest.mark.skipif(not FFMPEG, reason="ffmpeg absent")


def test_resultat_analyse_json(moteur, tmp_path, sources):
    d = preparer(tmp_path, sources, {
        "A original.mp4": "A.mp4",
        "copie.mp4": "A.mp4",
        "B unique.mp4": "B.mp4",
    })
    resultat = moteur.analyser(d)
    brut = json.dumps(resultat.to_dict(), ensure_ascii=False)
    data = json.loads(brut)
    assert data["type"] == "analyse"
    assert data["dossier"] == str(d)
    assert len(data["videos"]) == 3
    for video in data["videos"]:
        assert set(video) >= {"chemin", "taille", "duree", "largeur", "hauteur", "codec", "a_du_son"}
    for item in data["a_ranger"]:
        assert item["categorie"] in {"copie exacte", "doublon", "peut-être coupée", "extrait"}
        json.dumps(item)


def test_resultat_comparaison_json(moteur, tmp_path, sources):
    a = tmp_path / "A"
    b = tmp_path / "B"
    a.mkdir()
    b.mkdir()
    (a / "original.mp4").write_bytes((sources / "A.mp4").read_bytes())
    (b / "copie.mp4").write_bytes((sources / "A.mp4").read_bytes())
    bilan = moteur.comparer_dossiers(a, b, internes=True)
    data = json.loads(json.dumps(bilan.to_dict(), ensure_ascii=False))
    assert data["type"] == "comparaison"
    assert data["deja"]
    assert data["internes_a"] is not None


def test_journal_rangement_json(moteur, tmp_path, sources):
    d = preparer(tmp_path, sources, {"A original.mp4": "A.mp4", "copie.mp4": "A.mp4"})
    journal = moteur.ranger(moteur.analyser(d))
    data = json.loads(json.dumps(journal.to_dict()))
    assert data["nb"] == len(data["deplacements"])
    moteur.annuler(journal)
