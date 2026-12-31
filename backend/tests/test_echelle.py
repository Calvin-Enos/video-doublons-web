from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from video_doublons.decisions import Decisions
from video_doublons_api.app import creer_app
from video_doublons_api.config import Config
from video_doublons_api.demo import resultat_demo

from .conftest import FFMPEG
from .test_api import preparer_dans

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


def test_demo_echelle_et_chemins_windows():
    data = resultat_demo()
    assert data["stats"]["nb_videos"] >= 1000
    assert len(data["groupes"][0]["membres"]) == 12
    assert data["stats"]["nb_groupes"] >= 9
    assert data["groupes"][0]["reference"]["chemin"].startswith("D:\\")
    assert "\\" in data["videos"][-1]["chemin"]


def test_conflit_ignore_et_historique(tmp_path, sources):
    videos = tmp_path / "videos"
    videos.mkdir()
    preparer_dans(videos, sources, {"original.mp4": "A.mp4", "copie.mp4": "A.mp4"})
    dest = videos / "_doublons"
    dest.mkdir()
    (dest / "copie.mp4").write_bytes(b"deja")
    (dest / "original.mp4").write_bytes(b"deja")
    app = creer_app(Config.depuis(racines=[videos], dossier_cache=tmp_path / "cache"))
    with TestClient(app) as client:
        job = client.post("/api/analyses", json={"dossier": str(videos)}).json()
        assert _attendre(client, job["id"])["statut"] == "termine"
        plan = client.post(f"/api/jobs/{job['id']}/rangement/apercu", json={"confirmer": False}).json()
        assert plan["nb_conflits"] >= 1
        assert plan["conflits"][0]["destination"]["nom"] != plan["conflits"][0]["destination_prevue"]["nom"]
        resultat = client.get(f"/api/jobs/{job['id']}/resultat").json()
        groupe = resultat["groupes"][0]["reference"]["chemin"]
        ignore = client.post(f"/api/jobs/{job['id']}/groupes/ignorer", json={"groupe": groupe}).json()
        assert ignore["groupes"][0]["statut"] == "Ignoré"
        assert ignore["groupes_traites"] == 1
        decisions = Decisions(tmp_path / "cache")
        assert groupe in decisions.ignores(ignore["dossier"]["chemin"])
        decisions.fermer()
        meilleure = client.get(f"/api/jobs/{job['id']}/meilleure-resolution").json()
        assert "définition" in meilleure["regle"]
        assert "groupes_touches" in meilleure
        assert "egalites" in meilleure
        exe = client.post(f"/api/jobs/{job['id']}/ranger", json={"confirmer": True}).json()
        assert exe["simulation"] is False
        lots = client.get("/api/rangements").json()
        assert lots and lots[0]["deplacements"]
        retour = client.post(f"/api/rangements/{lots[0]['id']}/annuler")
        assert retour.status_code == 200
        derniere = client.get("/api/derniere-analyse")
        assert derniere.status_code == 200
        assert derniere.json()["resultat"]["videos"]


def test_retirer_du_groupe_persiste(tmp_path, sources):
    videos = tmp_path / "videos"
    videos.mkdir()
    preparer_dans(videos, sources, {"original.mp4": "A.mp4", "copie.mp4": "A.mp4", "autre.mp4": "A.mp4"})
    cache = tmp_path / "cache"
    app = creer_app(Config.depuis(racines=[videos], dossier_cache=cache))
    with TestClient(app) as client:
        job = client.post("/api/analyses", json={"dossier": str(videos)}).json()
        assert _attendre(client, job["id"])["statut"] == "termine"
        resultat = client.get(f"/api/jobs/{job['id']}/resultat").json()
        groupe = resultat["groupes"][0]
        membre = next(m["chemin"] for m in groupe["membres"] if m["chemin"] != groupe["reference"]["chemin"])
        apres = client.post(
            f"/api/jobs/{job['id']}/groupes/retirer",
            json={"groupe": groupe["reference"]["chemin"], "chemin": membre},
        ).json()
        assert membre not in {m["chemin"] for m in apres["groupes"][0]["membres"]}
        copie = apres["groupes"][0]["copies"][0]
        assert "score" in copie and "raison" in copie
        assert apres["videos"][0]["codec"]
        assert "date" in apres["videos"][0]
        assert apres["videos"][0]["bande"]
