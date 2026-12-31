from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from video_doublons_api.app import creer_app
from video_doublons_api.config import Config
from video_doublons_api.import_videos import verifier_url_sure

from .conftest import FFMPEG

pytestmark = pytest.mark.skipif(not FFMPEG, reason="ffmpeg absent")


@pytest.fixture
def client(tmp_path, monkeypatch):
    videos = tmp_path / "videos"
    videos.mkdir()
    cache = tmp_path / "cache"
    monkeypatch.setenv("VIDEO_DOUBLONS_IMPORT_TAILLE_MAX", str(8 * 1024 ** 3))
    app = creer_app(Config.depuis(racines=[videos], dossier_cache=cache))
    with TestClient(app) as c:
        c.videos = videos  # type: ignore[attr-defined]
        yield c


def _ouvrir(client, nom: str, taille: int, relatif: str = ""):
    r = client.post("/api/imports", json={"nom": nom, "taille": taille, "racine": str(client.videos), "relatif": relatif})
    assert r.status_code == 200, r.text
    return r.json()


def test_morceaux_et_reprise(client, sources):
    data = (sources / "A.mp4").read_bytes()
    session = _ouvrir(client, "clip.mp4", len(data))
    milieu = len(data) // 2
    r = client.patch(f"/api/imports/{session['id']}", content=data[:milieu], headers={"Upload-Offset": "0"})
    assert r.status_code == 200
    assert r.json()["offset"] == milieu
    etat = client.get(f"/api/imports/{session['id']}").json()
    assert etat["offset"] == milieu
    mauvais = client.patch(f"/api/imports/{session['id']}", content=data[milieu:], headers={"Upload-Offset": "0"})
    assert mauvais.status_code == 409
    r = client.patch(f"/api/imports/{session['id']}", content=data[milieu:], headers={"Upload-Offset": str(milieu)})
    assert r.status_code == 200
    fin = client.post(f"/api/imports/{session['id']}/terminer")
    assert fin.status_code == 200, fin.text
    cible = Path(fin.json()["fichier"]["chemin"])
    assert cible.is_file()
    assert cible.read_bytes() == data
    assert "_doublons" not in cible.parts
    assert "imports" in cible.parts


def test_conflit_suffixe(client, sources):
    data = (sources / "A.mp4").read_bytes()
    premier = _ouvrir(client, "clip.mp4", len(data))
    client.patch(f"/api/imports/{premier['id']}", content=data, headers={"Upload-Offset": "0"})
    fin1 = client.post(f"/api/imports/{premier['id']}/terminer").json()
    second = _ouvrir(client, "clip.mp4", len(data))
    client.patch(f"/api/imports/{second['id']}", content=data, headers={"Upload-Offset": "0"})
    fin2 = client.post(f"/api/imports/{second['id']}/terminer").json()
    assert Path(fin1["fichier"]["chemin"]).name == "clip.mp4"
    assert Path(fin2["fichier"]["chemin"]).name == "clip (2).mp4"
    assert Path(fin1["fichier"]["chemin"]).read_bytes() == data


def test_refuse_non_video(client):
    data = b"ceci n'est pas une video"
    session = _ouvrir(client, "faux.mp4", len(data))
    client.patch(f"/api/imports/{session['id']}", content=data, headers={"Upload-Offset": "0"})
    fin = client.post(f"/api/imports/{session['id']}/terminer")
    assert fin.status_code == 400
    assert not list(client.videos.rglob("faux.mp4"))


def test_refuse_extension(client):
    r = client.post("/api/imports", json={"nom": "notes.txt", "taille": 12, "racine": str(client.videos)})
    assert r.status_code == 400


def test_taille_max(tmp_path, sources, monkeypatch):
    videos = tmp_path / "videos"
    videos.mkdir()
    monkeypatch.setenv("VIDEO_DOUBLONS_IMPORT_TAILLE_MAX", "1000")
    app = creer_app(Config(
        racines=[videos], dossier_cache=tmp_path / "cache", import_taille_max=1000,
    ))
    data = (sources / "A.mp4").read_bytes()
    assert len(data) > 1000
    with TestClient(app) as client:
        r = client.post("/api/imports", json={"nom": "gros.mp4", "taille": len(data), "racine": str(videos)})
        assert r.status_code == 413


def test_ssrf_refuse_localhost_et_prive():
    with pytest.raises(Exception):
        verifier_url_sure("http://127.0.0.1/video.mp4", privees=False)
    with pytest.raises(Exception):
        verifier_url_sure("http://localhost/video.mp4", privees=False)
    with pytest.raises(Exception):
        verifier_url_sure("http://192.168.1.20/video.mp4", privees=False)
    with pytest.raises(Exception):
        verifier_url_sure("http://169.254.1.1/video.mp4", privees=False)
    with pytest.raises(Exception):
        verifier_url_sure("ftp://example.com/video.mp4", privees=False)


def test_import_url_locale_si_autorise(client, sources, monkeypatch):
    data = (sources / "B.mp4").read_bytes()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Disposition", 'attachment; filename="depuis-nas.mp4"')
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *_args):
            return

    serveur = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=serveur.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{serveur.server_address[1]}/depuis-nas.mp4"
        refuse = client.post("/api/imports/url", json={"urls": [url], "racine": str(client.videos)})
        assert refuse.status_code == 400
        monkeypatch.setenv("VIDEO_DOUBLONS_IMPORT_URL_PRIVEES", "1")
        ok = client.post("/api/imports/url", json={"urls": [url], "racine": str(client.videos)})
        assert ok.status_code == 200, ok.text
        job = ok.json()["id"]
        with client.stream("GET", f"/api/imports/url/{job}/evenements") as flux:
            texte = "".join(flux.iter_text())
        assert "termine" in texte
        assert (next(client.videos.rglob("depuis-nas.mp4"))).read_bytes() == data
    finally:
        serveur.shutdown()
