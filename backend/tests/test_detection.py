from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from video_doublons import AnalyseAnnulee, Annulation, Moteur, OptionsAnalyse

from .conftest import FFMPEG, categories_a_ranger, ff, preparer

pytestmark = pytest.mark.skipif(not FFMPEG, reason="ffmpeg absent")


def test_copie_exacte_et_reencodage(moteur, tmp_path, sources):
    d = preparer(tmp_path, sources, {
        "A original.mp4": "A.mp4",
        "copie/A copie.mp4": "A.mp4",
        "sous/A 240p.mkv": "A240.mkv",
        "B unique.mp4": "B.mp4",
    })
    resultat = moteur.analyser(d)
    noms = categories_a_ranger(resultat)
    assert "B unique.mp4" not in noms
    ranges = set(noms)
    assert ranges <= {"A original.mp4", "A copie.mp4", "A 240p.mkv"}
    assert len(ranges) == 2
    cats = set(noms.values())
    assert "copie exacte" in cats or "doublon" in cats
    assert resultat.groupes[0]["reference"]["nom"] in {"A original.mp4", "A copie.mp4"}
    assert "A 240p.mkv" in noms
    assert resultat.groupes[0]["reference"]["largeur"] >= 640


def test_peut_etre_coupee(moteur, tmp_path, sources):
    d = preparer(tmp_path, sources, {
        "A original.mp4": "A.mp4",
        "sous/A 240p.mkv": "A240.mkv",
        "A coupee.mp4": "A11.mp4",
    })
    resultat = moteur.analyser(d)
    noms = categories_a_ranger(resultat)
    assert noms.get("A coupee.mp4") == "peut-être coupée"
    assert resultat.groupes[0]["reference"]["nom"] == "A original.mp4"
    assert "A original.mp4" not in noms


def test_extrait_video_complete_gardee(moteur, tmp_path, sources):
    d = preparer(tmp_path, sources, {
        "A original.mp4": "A.mp4",
        "A extrait.mp4": "A6.mp4",
        "B unique.mp4": "B.mp4",
    })
    resultat = moteur.analyser(d)
    noms = categories_a_ranger(resultat)
    assert noms == {"A extrait.mp4": "extrait"}
    assert any(e["video"]["nom"] == "A extrait.mp4" for e in resultat.extraits)


def test_autre_son_non_range(moteur, tmp_path, sources):
    d = preparer(tmp_path, sources, {
        "A original.mp4": "A.mp4",
        "sous/A 240p.mkv": "A240.mkv",
        "A autre son.mp4": "Ason.mp4",
    })
    resultat = moteur.analyser(d)
    noms = categories_a_ranger(resultat)
    assert "A autre son.mp4" not in noms
    laissees = [x for x in resultat.doublons if x["video"]["nom"] == "A autre son.mp4"]
    assert laissees
    assert laissees[0]["a_ranger"] is False


def test_a_verifier_plan_fixe(moteur, tmp_path):
    d = tmp_path / "videos"
    d.mkdir()
    son = "anoisesrc=d=30:c=pink:seed=3,volume='0.3+0.7*abs(sin(t*1.7))':eval=frame"
    ff("-f", "lavfi", "-i", "color=c=gray:s=640x360:r=25", "-f", "lavfi", "-i", son,
       "-t", "30", "-c:v", "libx264", "-preset", "veryfast", "-g", "25", "-c:a", "aac", d / "fixe1.mp4")
    ff("-f", "lavfi", "-i", "color=c=gray:s=640x360:r=25", "-f", "lavfi", "-i", son,
       "-t", "30", "-vf", "hue=h=40", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
       "-g", "25", "-c:a", "aac", d / "fixe2.mp4")
    resultat = moteur.analyser(d.resolve())
    assert resultat.a_verifier
    assert not resultat.a_ranger


def test_dossier_doublons_ignore(moteur, tmp_path, sources):
    d = preparer(tmp_path, sources, {"A original.mp4": "A.mp4"})
    ranges = d / "_doublons"
    ranges.mkdir()
    shutil.copy2(sources / "A.mp4", ranges / "A copie.mp4")
    resultat = moteur.analyser(d)
    assert len(resultat.videos) == 1
    assert not resultat.a_ranger


def test_progression_et_annulation(moteur, tmp_path, sources):
    d = preparer(tmp_path, sources, {
        "A original.mp4": "A.mp4",
        "B unique.mp4": "B.mp4",
        "A 240p.mkv": "A240.mkv",
    })
    vus = []
    resultat = moteur.analyser(d, progression=vus.append)
    assert vus
    assert {p.etape for p in vus} >= {"recherche", "analyse"}
    json.dumps(resultat.to_dict())

    jeton = Annulation()
    jeton.annuler()
    with pytest.raises(AnalyseAnnulee):
        moteur.analyser(d, annulation=jeton)


def test_iterateur_progression(moteur, tmp_path, sources):
    d = preparer(tmp_path, sources, {"A original.mp4": "A.mp4", "B unique.mp4": "B.mp4"})
    evenements = list(moteur.analyser_iter(d))
    assert evenements
    assert hasattr(evenements[-1], "to_dict")
    assert evenements[-1].dossier == str(d)


def test_options_ssd(moteur, tmp_path, sources):
    d = preparer(tmp_path, sources, {"A original.mp4": "A.mp4", "copie.mp4": "A.mp4"})
    resultat = moteur.analyser(d, options=OptionsAnalyse(ssd=True))
    assert resultat.a_ranger
