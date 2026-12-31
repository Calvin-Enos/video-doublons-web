from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from video_doublons import Moteur

FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
F = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]


def ff(*args) -> None:
    subprocess.run(F + [str(a) for a in args], check=True, capture_output=True)


@pytest.fixture
def moteur(tmp_path) -> Moteur:
    return Moteur(dossier_cache=tmp_path / "cache")


@pytest.fixture(scope="session")
def sources(tmp_path_factory):
    if not FFMPEG:
        pytest.skip("ffmpeg absent")
    d = tmp_path_factory.mktemp("sources")
    ff("-f", "lavfi", "-i", "life=s=640x360:seed=11:mold=10:r=25:ratio=0.3,format=yuv420p",
       "-f", "lavfi", "-i",
       "anoisesrc=d=12:c=pink:seed=1,volume='0.3+0.7*abs(sin(t*1.7))':eval=frame,aecho=0.8:0.7:60:0.4",
       "-t", "12", "-c:v", "libx264", "-preset", "veryfast", "-g", "25", "-c:a", "aac", "-b:a", "96k",
       d / "A.mp4")
    ff("-f", "lavfi", "-i", "cellauto=s=640x360:rule=110:r=25,format=yuv420p",
       "-f", "lavfi", "-i",
       "anoisesrc=d=10:c=brown:seed=7,volume='0.2+0.8*abs(sin(t*0.9))':eval=frame",
       "-t", "10", "-c:v", "libx264", "-preset", "veryfast", "-g", "25", "-c:a", "aac", "-b:a", "96k",
       d / "B.mp4")
    ff("-i", d / "A.mp4", "-vf", "scale=426:240", "-c:v", "libx264", "-preset", "veryfast", "-crf", "32",
       "-g", "25", "-c:a", "aac", "-b:a", "64k", d / "A240.mkv")
    ff("-i", d / "A.mp4", "-t", "11", "-c:v", "libx264", "-preset", "veryfast", "-g", "25", "-c:a", "aac",
       d / "A11.mp4")
    ff("-i", d / "A.mp4", "-t", "6", "-c:v", "libx264", "-preset", "veryfast", "-g", "25", "-c:a", "aac",
       d / "A6.mp4")
    ff("-i", d / "A.mp4", "-f", "lavfi", "-i",
       "anoisesrc=d=12:c=white:seed=99,volume='0.2+0.8*abs(sin(t*2.3))':eval=frame",
       "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-shortest", d / "Ason.mp4")
    return d


def preparer(tmp_path: Path, sources: Path, fichiers: dict) -> Path:
    d = tmp_path / "videos"
    d.mkdir()
    for nom, src in fichiers.items():
        cible = d / nom
        cible.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(sources / src, cible)
    return d.resolve()


def categories_a_ranger(resultat) -> dict:
    return {Path(item["video"]["chemin"]).name: item["categorie"] for item in resultat.a_ranger}
