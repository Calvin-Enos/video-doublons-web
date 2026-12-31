from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from .conftest import FFMPEG, ff, preparer

pytestmark = pytest.mark.skipif(not FFMPEG, reason="ffmpeg absent")


def test_comparer_copie_extrait_uniques(moteur, tmp_path, sources):
    dossier_a, dossier_b = tmp_path / "ref", tmp_path / "lot"
    dossier_a.mkdir()
    dossier_b.mkdir()
    shutil.copy2(sources / "A.mp4", dossier_a / "original.mp4")
    shutil.copy2(sources / "B.mp4", dossier_a / "seulementA.mp4")
    shutil.copy2(sources / "A.mp4", dossier_b / "copie.mp4")
    shutil.copy2(sources / "A6.mp4", dossier_b / "extrait.mp4")
    shutil.copy2(sources / "B.mp4", dossier_b / "autre.mp4")
    ff("-f", "lavfi", "-i", "life=s=320x240:seed=99:mold=10:r=25:ratio=0.2,format=yuv420p",
       "-f", "lavfi", "-i",
       "anoisesrc=d=8:c=white:seed=3,volume='0.4+0.6*abs(sin(t*2.1))':eval=frame",
       "-t", "8", "-c:v", "libx264", "-preset", "veryfast", "-g", "25", "-c:a", "aac",
       dossier_b / "uniqueB.mp4")
    bilan = moteur.comparer_dossiers(dossier_a, dossier_b, internes=False)
    noms_deja = {Path(d["video"]["chemin"]).name: d["categorie"] for d in bilan.deja}
    assert "copie.mp4" in noms_deja
    assert noms_deja.get("extrait.mp4") == "extrait"
    assert "autre.mp4" in noms_deja
    seuls_a = {Path(v["chemin"]).name for v in bilan.seulement_a}
    seuls_b = {Path(v["chemin"]).name for v in bilan.seulement_b}
    assert "uniqueB.mp4" in seuls_b
    assert "seulementA.mp4" not in seuls_a or "seulementA.mp4" in {
        Path(d["reference"]["chemin"]).name for d in bilan.deja
    }
    a_ranger = {Path(d["video"]["chemin"]).name for d in bilan.a_ranger}
    assert "copie.mp4" in a_ranger
    assert all(Path(d["video"]["chemin"]).is_relative_to(dossier_b.resolve())
               or str(dossier_b.resolve()) in d["video"]["chemin"]
               for d in bilan.a_ranger)


def test_internes_listes_si_demande(moteur, tmp_path, sources):
    dossier_a, dossier_b = tmp_path / "ref", tmp_path / "lot"
    dossier_a.mkdir()
    dossier_b.mkdir()
    shutil.copy2(sources / "A.mp4", dossier_a / "original.mp4")
    shutil.copy2(sources / "A.mp4", dossier_a / "copieA.mp4")
    shutil.copy2(sources / "B.mp4", dossier_b / "seulB.mp4")
    bilan = moteur.comparer_dossiers(dossier_a, dossier_b, internes=True)
    assert bilan.internes_a is not None
    assert bilan.internes_a["a_ranger"]
    noms = {Path(d["video"]["chemin"]).name for d in bilan.internes_a["a_ranger"]}
    assert noms <= {"original.mp4", "copieA.mp4"}
    assert (dossier_a / "original.mp4").exists()
    assert (dossier_a / "copieA.mp4").exists()


def test_meme_dossier_refuse(moteur, tmp_path, sources):
    d = preparer(tmp_path, sources, {"A original.mp4": "A.mp4"})
    with pytest.raises(ValueError):
        moteur.comparer_dossiers(d, d)
