from __future__ import annotations

import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from video_doublons.selection import RangementRefuse
from video_doublons_api.app import creer_app
from video_doublons_api.config import Config
from video_doublons_api.resultats import stats_depuis

from .conftest import FFMPEG, preparer
from .test_api import preparer_dans
from .test_parite import SCRIPT, _bilan_console, _charger_console

pytestmark = pytest.mark.skipif(not FFMPEG, reason="ffmpeg absent")


def _attendre(client, job_id):
    debut = time.monotonic()
    etat = {}
    while time.monotonic() - debut < 90:
        etat = client.get(f"/api/jobs/{job_id}").json()
        if etat["statut"] in ("termine", "erreur", "annule"):
            return etat
        time.sleep(0.05)
    raise AssertionError(etat)


def test_espace_recuperable_exclut_original(moteur, tmp_path, sources):
    d = preparer(tmp_path, sources, {
        "original.mp4": "A.mp4",
        "copie.mp4": "A.mp4",
        "unique.mp4": "B.mp4",
    })
    resultat = moteur.analyser(d)
    stats = stats_depuis(resultat)
    refs = {g["reference"]["chemin"] for g in resultat.groupes}
    tailles = {v["chemin"]: v["taille"] for v in resultat.videos}
    attendu = sum(item["video"]["taille"] for item in resultat.a_ranger if item["video"]["chemin"] not in refs)
    assert stats["espace_recuperable"] == attendu
    assert stats["espace_recuperable"] == sum(
        tailles[item["video"]["chemin"]] for item in resultat.a_ranger
    )
    assert stats["espace_recuperable"] < sum(tailles[c] for g in resultat.groupes for c in [m["chemin"] for m in g["membres"]])
    assert all(item["video"]["chemin"] not in refs for item in resultat.a_ranger)
    assert stats["nb_videos"] == 3
    assert len(resultat.a_ranger) == 1


def test_refuse_de_ranger_tout_le_groupe(moteur, tmp_path, sources):
    d = preparer(tmp_path, sources, {"original.mp4": "A.mp4", "copie.mp4": "A.mp4"})
    resultat = moteur.analyser(d)
    membres = [m["chemin"] for m in resultat.groupes[0]["membres"]]
    with pytest.raises(RangementRefuse, match="tous les membres"):
        moteur.ranger(resultat, chemins=membres)
    assert (d / "original.mp4").exists()
    assert (d / "copie.mp4").exists()


def test_garder_l_autre_copie(moteur, tmp_path, sources):
    d = preparer(tmp_path, sources, {"original.mp4": "A.mp4", "copie.mp4": "A.mp4"})
    resultat = moteur.analyser(d)
    reference = resultat.groupes[0]["reference"]["chemin"]
    autre = next(m["chemin"] for m in resultat.groupes[0]["membres"] if m["chemin"] != reference)
    journal = moteur.ranger(resultat, conserves=[autre])
    assert not journal.erreurs
    assert Path(autre).exists()
    assert not Path(reference).exists()
    moteur.annuler(journal)
    assert Path(reference).exists()


def test_api_refuse_groupe_entier_et_espace(tmp_path, sources):
    videos = tmp_path / "videos"
    videos.mkdir()
    preparer_dans(videos, sources, {"original.mp4": "A.mp4", "copie.mp4": "A.mp4", "unique.mp4": "B.mp4"})
    app = creer_app(Config.depuis(racines=[videos], dossier_cache=tmp_path / "cache"))
    with TestClient(app) as client:
        job = client.post("/api/analyses", json={"dossier": str(videos)}).json()
        assert _attendre(client, job["id"])["statut"] == "termine"
        resultat = client.get(f"/api/jobs/{job['id']}/resultat").json()
        groupe = resultat["groupes"][0]
        membres = [m["chemin"] for m in groupe["membres"]]
        conserve = groupe["reference"]["chemin"]
        assert resultat["stats"]["espace_recuperable"] == sum(
            item["video"]["taille"] for item in resultat["a_ranger"]
        )
        assert conserve not in {item["video"]["chemin"] for item in resultat["a_ranger"]}
        refus = client.post(
            f"/api/jobs/{job['id']}/rangement/apercu",
            json={"confirmer": False, "chemins": membres},
        )
        assert refus.status_code == 409
        plan = client.post(
            f"/api/jobs/{job['id']}/rangement/apercu",
            json={"confirmer": False},
        ).json()
        assert plan["nb"] == 1
        assert plan["conserves"][0]["chemin"] == conserve
        assert plan["deplacements"][0]["source"]["chemin"] != conserve
        assert (videos / "original.mp4").exists()
        assert (videos / "copie.mp4").exists()


def test_api_garde_la_meilleure_definition(tmp_path, sources):
    videos = tmp_path / "videos"
    videos.mkdir()
    preparer_dans(videos, sources, {
        "original.mp4": "A.mp4",
        "copie.mp4": "A.mp4",
        "leger.mkv": "A240.mkv",
    })
    app = creer_app(Config.depuis(racines=[videos], dossier_cache=tmp_path / "cache"))
    with TestClient(app) as client:
        job = client.post("/api/analyses", json={"dossier": str(videos)}).json()
        assert _attendre(client, job["id"])["statut"] == "termine"
        resultat = client.get(f"/api/jobs/{job['id']}/resultat").json()
        garde = resultat["groupes"][0]["reference"]
        assert garde["nom"] != "leger.mkv"
        assert garde["largeur"] * garde["hauteur"] >= 640 * 360
        ranges = {item["video"]["nom"] for item in resultat["a_ranger"]}
        assert "leger.mkv" in ranges
        assert garde["nom"] not in ranges
        assert resultat["stats"]["espace_recuperable"] == sum(item["video"]["taille"] for item in resultat["a_ranger"])
        plan = client.post(f"/api/jobs/{job['id']}/rangement/apercu", json={"confirmer": False}).json()
        assert plan["conserves"][0]["nom"] == garde["nom"]
        assert all(dep["source"]["nom"] != garde["nom"] for dep in plan["deplacements"])


@pytest.mark.skipif(not SCRIPT.is_file(), reason="outil console video-doublons introuvable")
def test_original_conserve_comme_la_console(moteur, tmp_path, sources, monkeypatch):
    console = _charger_console()
    monkeypatch.setattr(console, "DOSSIER_CACHE", tmp_path / "cache_console")
    monkeypatch.setattr(console, "DOSSIER_RECAP", tmp_path / "recap_console")
    console._identiques.clear()
    console._arret.clear()
    d = preparer(tmp_path, sources, {"original.mp4": "A.mp4", "copie.mp4": "A.mp4"})
    videos_c, _, _ = console.analyser(d)
    relations_c = console.comparer(videos_c)
    groupes = console.grouper(videos_c, relations_c)
    fiches = [[console.comparer_a_ref(videos_c[g[0]], videos_c[n]) for n in g[1:]] for g in groupes]
    gardes_console = {str(videos_c[g[0]].chemin) for g in groupes}
    gain_console = sum(console.gain(copies) for copies in fiches)

    resultat = moteur.analyser(d)
    gardes_web = {g["reference"]["chemin"] for g in resultat.groupes}
    # Copies identiques : les deux outils gardent un seul fichier, le chemin le plus court côté web.
    assert len(gardes_web) == 1
    assert len(gardes_console) == 1
    assert stats_depuis(resultat)["espace_recuperable"] == gain_console
    ranges = {item["video"]["chemin"] for item in resultat.a_ranger}
    assert ranges.isdisjoint(gardes_web)


def test_garde_la_meilleure_definition(moteur, tmp_path, sources):
    d = preparer(tmp_path, sources, {
        "original.mp4": "A.mp4",
        "copie.mp4": "A.mp4",
        "leger.mkv": "A240.mkv",
    })
    resultat = moteur.analyser(d)
    groupe = resultat.groupes[0]
    garde = groupe["reference"]
    assert garde["largeur"] * garde["hauteur"] == max(m["largeur"] * m["hauteur"] for m in groupe["membres"])
    assert garde["nom"] != "leger.mkv"
    ranges = {item["video"]["nom"] for item in resultat.a_ranger}
    assert "leger.mkv" in ranges
    assert garde["nom"] not in ranges
    espace = stats_depuis(resultat)["espace_recuperable"]
    assert espace == sum(item["video"]["taille"] for item in resultat.a_ranger)
    assert espace < sum(m["taille"] for m in groupe["membres"])
    assert garde["taille"] not in {item["video"]["taille"] for item in resultat.a_ranger} or garde["nom"] not in ranges
