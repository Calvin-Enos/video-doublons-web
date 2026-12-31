from __future__ import annotations

import time
from pathlib import Path

import pytest

from video_doublons import destination_prevue
from video_doublons.rangement import destination_pour_racines
from video_doublons_api.app import creer_app
from video_doublons_api.apercu import apercu_rangement
from video_doublons_api.config import Config

from .conftest import FFMPEG, preparer

pytestmark = pytest.mark.skipif(not FFMPEG, reason="ffmpeg absent")


def test_chemin_cible_reprend_arborescence(tmp_path):
    racine = tmp_path / "Videos"
    source = racine / "Saison 2024" / "lot 01" / "copie du voyage 01.mp4"
    source.parent.mkdir(parents=True)
    source.write_bytes(b"x")
    cible = destination_prevue(source, racine, racine / "_doublons")
    assert cible == racine / "_doublons" / "Saison 2024" / "lot 01" / "copie du voyage 01.mp4"
    assert "_doublons" not in source.relative_to(racine).parts[:-1]


def test_rangement_chemin_cible_et_pas_de_doublons_par_dossier(moteur, tmp_path, sources):
    d = preparer(tmp_path, sources, {
        "A original.mp4": "A.mp4",
        "Saison 2024/lot 01/copie du voyage 01.mp4": "A.mp4",
    })
    resultat = moteur.analyser(d)
    journal = moteur.ranger(resultat)
    assert journal.deplacements
    cible = d / "_doublons" / "Saison 2024" / "lot 01" / "copie du voyage 01.mp4"
    assert cible.is_file()
    assert not (d / "Saison 2024" / "lot 01" / "_doublons").exists()
    assert not (d / "Saison 2024" / "_doublons").exists()


def test_comparaison_range_dans_la_racine_du_fichier(moteur, tmp_path, sources):
    a, b = tmp_path / "A", tmp_path / "B"
    (a / "Saison").mkdir(parents=True)
    (b / "Saison").mkdir(parents=True)
    (a / "Saison" / "original.mp4").write_bytes((sources / "A.mp4").read_bytes())
    (b / "Saison" / "copie.mp4").write_bytes((sources / "A.mp4").read_bytes())
    bilan = moteur.comparer_dossiers(a, b)
    apercu = apercu_rangement(bilan)
    assert apercu["deplacements"]
    for dep in apercu["deplacements"]:
        source = Path(dep["source"]["chemin"])
        destination = Path(dep["destination"]["chemin"])
        racine = Path(dep["racine"]["chemin"])
        assert destination == racine / "_doublons" / source.relative_to(racine)
        assert racine in {a.resolve(), b.resolve()}
    journal = moteur.ranger(bilan)
    assert (b / "_doublons" / "Saison" / "copie.mp4").is_file()
    assert not (a / "_doublons").exists()
    assert not (b / "Saison" / "_doublons").exists()
    moteur.annuler(journal)
    assert (b / "Saison" / "copie.mp4").is_file()


def test_comparaison_fichier_a_va_dans_doublons_de_a(moteur, tmp_path, sources):
    a, b = tmp_path / "A", tmp_path / "B"
    a.mkdir()
    b.mkdir()
    (a / "original.mp4").write_bytes((sources / "A.mp4").read_bytes())
    (b / "copie.mp4").write_bytes((sources / "A.mp4").read_bytes())
    bilan = moteur.comparer_dossiers(a, b)
    journal = moteur.ranger(bilan, conserves=[str((b / "copie.mp4").resolve())])
    assert (b / "copie.mp4").exists()
    assert not (a / "original.mp4").exists()
    assert (a / "_doublons" / "original.mp4").is_file()
    assert not (b / "_doublons" / "original.mp4").exists()
    moteur.annuler(journal)
    assert (a / "original.mp4").is_file()


def test_conflit_suffixe_et_apercu(moteur, tmp_path, sources):
    d = preparer(tmp_path, sources, {
        "A original.mp4": "A.mp4",
        "lot/copie.mp4": "A.mp4",
    })
    resultat = moteur.analyser(d)
    assert resultat.a_ranger
    source = Path(resultat.a_ranger[0]["video"]["chemin"])
    prevue = d / "_doublons" / source.relative_to(d)
    prevue.parent.mkdir(parents=True, exist_ok=True)
    prevue.write_bytes(b"deja")
    apercu = apercu_rangement(resultat)
    assert apercu["nb_conflits"] >= 1
    conflit = apercu["conflits"][0]
    assert Path(conflit["destination_prevue"]["chemin"]) == prevue
    assert " (2)" in conflit["destination"]["nom"]
    journal = moteur.ranger(resultat)
    assert prevue.read_bytes() == b"deja"
    assert Path(apercu["conflits"][0]["destination"]["chemin"]).is_file()
    moteur.annuler(journal)


def test_annulation_supprime_dossiers_vides(moteur, tmp_path, sources):
    d = preparer(tmp_path, sources, {
        "A original.mp4": "A.mp4",
        "Saison 2024/lot 01/copie.mp4": "A.mp4",
    })
    resultat = moteur.analyser(d)
    journal = moteur.ranger(resultat)
    assert (d / "_doublons" / "Saison 2024" / "lot 01" / "copie.mp4").is_file()
    retour = moteur.annuler(journal)
    assert not retour.erreurs
    assert (d / "Saison 2024" / "lot 01" / "copie.mp4").is_file()
    assert not (d / "_doublons").exists()


def test_doublons_exclus_a_tous_les_niveaux(moteur, tmp_path, sources):
    d = preparer(tmp_path, sources, {"A original.mp4": "A.mp4"})
    nested = d / "Saison 2024" / "_doublons"
    nested.mkdir(parents=True)
    (d / "_doublons").mkdir()
    (nested / "ancienne copie.mp4").write_bytes((sources / "A.mp4").read_bytes())
    (d / "_doublons" / "racine copie.mp4").write_bytes((sources / "A.mp4").read_bytes())
    resultat = moteur.analyser(d)
    noms = {Path(v["chemin"]).name for v in resultat.to_dict()["videos"]}
    assert noms == {"A original.mp4"}
    assert not resultat.a_ranger


def test_destination_pour_racines_choisit_a_ou_b(tmp_path):
    a, b = tmp_path / "A", tmp_path / "B"
    fa = a / "x" / "f.mp4"
    fb = b / "y" / "g.mp4"
    fa.parent.mkdir(parents=True)
    fb.parent.mkdir(parents=True)
    fa.write_bytes(b"a")
    fb.write_bytes(b"b")
    assert destination_pour_racines(fa, [a, b]) == a / "_doublons" / "x" / "f.mp4"
    assert destination_pour_racines(fb, [a, b]) == b / "_doublons" / "y" / "g.mp4"


def test_api_apercu_conflit(tmp_path, sources):
    from fastapi.testclient import TestClient

    videos = preparer(tmp_path, sources, {
        "A original.mp4": "A.mp4",
        "lot/copie.mp4": "A.mp4",
    })
    app = creer_app(Config(racines=[videos], dossier_cache=tmp_path / "cache"))
    with TestClient(app) as client:
        job = client.post("/api/analyses", json={"dossier": str(videos)}).json()
        for _ in range(200):
            etat = client.get(f"/api/jobs/{job['id']}").json()
            if etat["statut"] in {"termine", "erreur"}:
                break
            time.sleep(0.05)
        assert etat["statut"] == "termine"
        resultat = client.get(f"/api/jobs/{job['id']}/resultat").json()
        source = Path(resultat["a_ranger"][0]["video"]["chemin"])
        prevue = videos / "_doublons" / source.relative_to(videos)
        prevue.parent.mkdir(parents=True, exist_ok=True)
        prevue.write_bytes(b"deja")
        plan = client.get(f"/api/jobs/{job['id']}/rangement/apercu").json()
        assert plan["nb_conflits"] >= 1
        assert plan["conflits"][0]["destination"]["nom"].endswith("(2).mp4")
