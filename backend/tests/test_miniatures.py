from __future__ import annotations

import os
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from video_doublons_api.app import creer_app
from video_doublons_api.config import Config
from video_doublons_api.miniatures import CacheMedias

from .conftest import FFMPEG, ff

pytestmark = pytest.mark.skipif(not FFMPEG, reason="ffmpeg absent")


@pytest.fixture
def video_couleur(tmp_path):
    chemin = tmp_path / "clip.mp4"
    ff("-f", "lavfi", "-i", "color=c=black:s=320x240:r=25:d=2",
       "-f", "lavfi", "-i", "testsrc=s=320x240:r=25:d=6",
       "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0",
       "-c:v", "libx264", "-preset", "veryfast", "-g", "25", chemin)
    return chemin


@pytest.fixture
def client_media(tmp_path, video_couleur):
    videos = tmp_path / "videos"
    videos.mkdir()
    cible = videos / "clip.mp4"
    cible.write_bytes(video_couleur.read_bytes())
    cache = tmp_path / "cache"
    app = creer_app(Config.depuis(racines=[videos], dossier_cache=cache, parallele_miniatures=1))
    with TestClient(app) as c:
        c.videos = videos  # type: ignore[attr-defined]
        c.cache = cache  # type: ignore[attr-defined]
        c.clip = cible  # type: ignore[attr-defined]
        yield c


def test_generation_evite_le_noir_et_ecrit_le_cache(tmp_path, video_couleur):
    cache = CacheMedias(tmp_path / "cache")
    meta = cache.generer(video_couleur)
    assert meta["repli"] is False
    assert meta["instant"] is not None and meta["instant"] >= 1.5
    dossier = cache.dossier_pour(video_couleur)
    for taille in (80, 160, 320):
        fichier = dossier / f"miniature-{taille}.webp"
        assert fichier.is_file() and fichier.stat().st_size > 0
        assert fichier.read_bytes()[:4] == b"RIFF"
    assert (dossier / "apercu.webp").is_file()
    assert meta["apercu"]["cases"] == 8
    assert meta["apercu"]["colonnes"] == 4
    assert not (video_couleur.parent / "miniature-160.webp").exists()


def test_cache_idempotent_puis_invalide(tmp_path, video_couleur):
    cache = CacheMedias(tmp_path / "cache")
    premier = cache.dossier_pour(video_couleur)
    cache.generer(video_couleur)
    mtime = (premier / "miniature-160.webp").stat().st_mtime_ns
    cache.generer(video_couleur)
    assert cache.dossier_pour(video_couleur) == premier
    assert (premier / "miniature-160.webp").stat().st_mtime_ns == mtime
    time.sleep(0.05)
    os.utime(video_couleur, None)
    second = cache.dossier_pour(video_couleur)
    assert second != premier
    cache.generer(video_couleur)
    assert (second / "miniature-160.webp").is_file()


def test_endpoints_miniature_apercu_etag(client_media):
    chemin = str(client_media.clip.resolve())
    r = client_media.get("/api/videos/miniature", params={"chemin": chemin, "taille": 160})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("image/webp")
    assert r.headers.get("etag")
    assert "max-age" in r.headers.get("cache-control", "")
    assert r.content[:4] == b"RIFF"
    encore = client_media.get("/api/videos/miniature", params={"chemin": chemin, "taille": 160},
                              headers={"If-None-Match": r.headers["etag"]})
    assert encore.status_code == 304
    apercu = client_media.get("/api/videos/apercu", params={"chemin": chemin})
    assert apercu.status_code == 200
    assert apercu.content[:4] == b"RIFF"
    meta = client_media.get("/api/videos/apercu/meta", params={"chemin": chemin})
    assert meta.status_code == 200
    data = meta.json()
    assert data["repli"] is False
    assert data["apercu"]["cases"] == 8
    hors = client_media.get("/api/videos/miniature", params={"chemin": "/etc/passwd"})
    assert hors.status_code == 403


def test_video_corrompue_repli_sans_crash(client_media):
    casse = client_media.videos / "casse.mp4"
    casse.write_bytes(b"ceci n'est pas une video")
    r = client_media.get("/api/videos/miniature", params={"chemin": str(casse.resolve())})
    assert r.status_code == 200
    assert r.headers.get("x-miniature-repli") == "1"
    meta = client_media.get("/api/videos/apercu/meta", params={"chemin": str(casse.resolve())})
    assert meta.json()["repli"] is True
    assert meta.json()["erreur"]


def test_resultat_reference_les_miniatures(client_media):
    lance = client_media.post("/api/analyses", json={"dossier": str(client_media.videos)})
    job_id = lance.json()["id"]
    debut = time.monotonic()
    etat = {}
    while time.monotonic() - debut < 90:
        etat = client_media.get(f"/api/jobs/{job_id}").json()
        if etat["statut"] in ("termine", "erreur", "annule"):
            break
        time.sleep(0.05)
    assert etat["statut"] == "termine"
    data = client_media.get(f"/api/jobs/{job_id}/resultat").json()
    video = data["videos"][0]
    assert video["miniature"].startswith("/api/videos/miniature?")
    assert "160" in video["miniatures"]
    assert video["apercu"].startswith("/api/videos/apercu?")
    image = client_media.get(video["miniature"])
    assert image.status_code == 200
    assert list(Path(client_media.cache).rglob("miniature-160.webp"))
