from __future__ import annotations

import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from video_doublons_api.app import creer_app
from video_doublons_api.config import Config

from .conftest import FFMPEG


def attendre(client: TestClient, job_id: str, timeout: float = 90.0) -> dict:
    debut = time.monotonic()
    while time.monotonic() - debut < timeout:
        r = client.get(f"/api/jobs/{job_id}")
        assert r.status_code == 200
        data = r.json()
        if data["statut"] in ("termine", "erreur", "annule"):
            return data
        time.sleep(0.05)
    raise AssertionError(f"job {job_id} toujours en cours")


@pytest.fixture
def client(tmp_path):
    videos = tmp_path / "videos"
    videos.mkdir()
    cache = tmp_path / "cache"
    app = creer_app(Config.depuis(racines=[videos], dossier_cache=cache))
    with TestClient(app) as c:
        c.videos = videos  # type: ignore[attr-defined]
        yield c


def test_sante_et_config(client):
    sante = client.get("/api/sante")
    assert sante.status_code == 200
    assert sante.json()["statut"] == "ok"
    cfg = client.get("/api/config")
    assert cfg.status_code == 200
    assert cfg.json()["racines"][0]["nom"] == "videos"
    openapi = client.get("/openapi.json")
    assert openapi.status_code == 200
    assert "Doublons vidéo" in openapi.json()["info"]["title"]


def test_refuse_hors_racines(client, tmp_path):
    hors = tmp_path / "ailleurs"
    hors.mkdir()
    r = client.post("/api/analyses", json={"dossier": str(hors)})
    assert r.status_code == 403
    traversee = str(client.videos / ".." / "ailleurs")
    r = client.post("/api/analyses", json={"dossier": traversee})
    assert r.status_code == 403
    r = client.get("/api/videos/flux", params={"chemin": str(hors / "x.mp4")})
    assert r.status_code in (403, 404)


def test_refuse_lien_symbolique_sortant(client, tmp_path):
    dehors = tmp_path / "secret"
    dehors.mkdir()
    cible = dehors / "film.mp4"
    cible.write_bytes(b"secret-bytes")
    lien = client.videos / "lien.mp4"
    lien.symlink_to(cible)
    r = client.get("/api/videos/flux", params={"chemin": str(lien)})
    assert r.status_code == 403
    dossier_lien = client.videos / "vers_dehors"
    dossier_lien.symlink_to(dehors)
    r = client.post("/api/analyses", json={"dossier": str(dossier_lien)})
    assert r.status_code == 403


def test_range_206_et_entetes(client):
    fichier = client.videos / "extrait.mp4"
    fichier.write_bytes(b"abcdefghijklmnopqrstuvwxyz")
    r = client.get("/api/videos/flux", params={"chemin": str(fichier)},
                   headers={"Range": "bytes=0-3"})
    assert r.status_code == 206
    assert r.content == b"abcd"
    assert r.headers["accept-ranges"] == "bytes"
    assert r.headers["content-range"] == "bytes 0-3/26"
    assert r.headers["content-type"].startswith("video/mp4")
    assert r.headers["content-length"] == "4"
    complet = client.get("/api/videos/flux", params={"chemin": str(fichier)})
    assert complet.status_code == 200
    assert complet.content == b"abcdefghijklmnopqrstuvwxyz"
    suffixe = client.get("/api/videos/flux", params={"chemin": str(fichier)},
                         headers={"Range": "bytes=-4"})
    assert suffixe.status_code == 206
    assert suffixe.content == b"wxyz"


@pytest.mark.skipif(not FFMPEG, reason="ffmpeg absent")
def test_job_analyse_sse_filtres(client, sources):
    preparer_dans(client.videos, sources, {
        "A original.mp4": "A.mp4",
        "copie.mp4": "A.mp4",
        "B unique.mp4": "B.mp4",
    })
    lance = client.post("/api/analyses", json={"dossier": str(client.videos)})
    assert lance.status_code == 200
    job_id = lance.json()["id"]
    with client.stream("GET", f"/api/jobs/{job_id}/evenements") as flux:
        texte = "".join(flux.iter_text())
    assert "event:" in texte
    etat = attendre(client, job_id)
    assert etat["statut"] == "termine"
    resultat = client.get(f"/api/jobs/{job_id}/resultat")
    assert resultat.status_code == 200
    data = resultat.json()
    assert data["dossier"]["chemin"] == str(client.videos.resolve())
    assert data["dossier"]["nom"] == "videos"
    video = data["videos"][0]
    assert video["chemin"]
    assert video["dossier"]
    assert video["nom"]
    stats = client.get(f"/api/jobs/{job_id}/stats").json()
    assert stats["nb_videos"] == 3
    assert stats["nb_a_ranger"] >= 1
    assert stats["espace_recuperable"] > 0
    page = client.get(f"/api/jobs/{job_id}/videos", params={"recherche": "copie", "taille": 10})
    assert page.status_code == 200
    noms = [e["nom"] for e in page.json()["elements"]]
    assert noms == ["copie.mp4"]
    elements = client.get(f"/api/jobs/{job_id}/elements", params={"a_ranger": True, "tri": "taille"})
    assert elements.status_code == 200
    assert elements.json()["total"] >= 1
    groupes = client.get(f"/api/jobs/{job_id}/groupes", params={"page": 1, "taille": 1})
    assert groupes.json()["total"] >= 1


@pytest.mark.skipif(not FFMPEG, reason="ffmpeg absent")
def test_job_comparaison(client, sources, tmp_path):
    # la fixture n'autorise que client.videos : on place A et B dedans
    a = client.videos / "A"
    b = client.videos / "B"
    a.mkdir()
    b.mkdir()
    (a / "original.mp4").write_bytes((sources / "A.mp4").read_bytes())
    (b / "copie.mp4").write_bytes((sources / "A.mp4").read_bytes())
    lance = client.post("/api/comparaisons", json={
        "dossier_a": str(a), "dossier_b": str(b), "internes": False,
    })
    job_id = lance.json()["id"]
    etat = attendre(client, job_id)
    assert etat["statut"] == "termine"
    data = client.get(f"/api/jobs/{job_id}/resultat").json()
    assert data["type"] == "comparaison"
    assert data["dossier_a"]["nom"] == "A"
    assert any(d["video"]["nom"] == "copie.mp4" for d in data["deja"])


@pytest.mark.skipif(not FFMPEG, reason="ffmpeg absent")
def test_annuler_job(client, sources):
    preparer_dans(client.videos, sources, {
        "A original.mp4": "A.mp4",
        "copie.mp4": "A.mp4",
        "B unique.mp4": "B.mp4",
        "A 240p.mkv": "A240.mkv",
    })
    lance = client.post("/api/analyses", json={"dossier": str(client.videos)})
    job_id = lance.json()["id"]
    annule = client.post(f"/api/jobs/{job_id}/annuler")
    assert annule.status_code == 200
    etat = attendre(client, job_id)
    assert etat["statut"] in ("annule", "termine")


@pytest.mark.skipif(not FFMPEG, reason="ffmpeg absent")
def test_ranger_simulation_puis_confirmation_et_annulation(client, sources):
    preparer_dans(client.videos, sources, {
        "A original.mp4": "A.mp4",
        "copie.mp4": "A.mp4",
    })
    lance = client.post("/api/analyses", json={"dossier": str(client.videos)})
    job_id = lance.json()["id"]
    assert attendre(client, job_id)["statut"] == "termine"
    apercu = client.get(f"/api/jobs/{job_id}/rangement/apercu")
    assert apercu.status_code == 200
    plan = apercu.json()
    assert plan["simulation"] is True
    assert plan["nb"] >= 1
    dep = plan["deplacements"][0]
    assert dep["source"]["chemin"]
    assert dep["source"]["nom"]
    assert "_doublons" in dep["destination"]["chemin"]
    sim = client.post(f"/api/jobs/{job_id}/ranger", json={"confirmer": False})
    assert sim.json()["simulation"] is True
    assert (client.videos / "copie.mp4").exists() or (client.videos / "A original.mp4").exists()
    avant = {p.name for p in client.videos.iterdir() if p.is_file()}
    exe = client.post(f"/api/jobs/{job_id}/ranger", json={"confirmer": True})
    assert exe.status_code == 200
    assert exe.json()["simulation"] is False
    assert exe.json()["deplacements"]
    dest = Path(exe.json()["deplacements"][0]["destination"]["chemin"])
    assert dest.is_file()
    assert not Path(exe.json()["deplacements"][0]["source"]["chemin"]).exists()
    retour = client.post(f"/api/jobs/{job_id}/rangement/annuler")
    assert retour.status_code == 200
    apres = {p.name for p in client.videos.iterdir() if p.is_file()}
    assert avant <= apres or (client.videos / "copie.mp4").exists()


def preparer_dans(dossier: Path, sources: Path, fichiers: dict) -> None:
    import shutil
    for nom, src in fichiers.items():
        cible = dossier / nom
        cible.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(sources / src, cible)
