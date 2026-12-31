from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from video_doublons_api.app import creer_app
from video_doublons_api.config import Config

from .conftest import FFMPEG
from .test_api import preparer_dans

pytestmark = pytest.mark.skipif(not FFMPEG, reason="ffmpeg absent")


def test_apercu_rangement_limite_a_la_selection(tmp_path, sources):
    videos = tmp_path / "videos"
    videos.mkdir()
    preparer_dans(videos, sources, {"original.mp4": "A.mp4", "copie.mp4": "A.mp4"})
    app = creer_app(Config.depuis(racines=[videos], dossier_cache=tmp_path / "cache"))
    with TestClient(app) as client:
        job = client.post("/api/analyses", json={"dossier": str(videos)}).json()
        debut = time.monotonic()
        while time.monotonic() - debut < 90:
            etat = client.get(f"/api/jobs/{job['id']}").json()
            if etat["statut"] in ("termine", "erreur", "annule"):
                break
            time.sleep(0.05)
        assert etat["statut"] == "termine"
        resultat = client.get(f"/api/jobs/{job['id']}/resultat").json()
        cible = resultat["a_ranger"][0]["video"]["chemin"]
        plan = client.post(
            f"/api/jobs/{job['id']}/rangement/apercu",
            json={"confirmer": False, "chemins": [cible]},
        ).json()
        assert plan["nb"] == 1
        assert plan["deplacements"][0]["source"]["chemin"] == cible
        assert "_doublons" in plan["deplacements"][0]["destination"]["chemin"]
