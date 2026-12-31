"""Miniatures WebP et planches d'aperçu, mises en cache hors des dossiers vidéo."""

from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional
from urllib.parse import quote

TAILLES = (80, 160, 320)
NB_CASES = 8
COLONNES = 4
LARGEUR_CASE = 160
SEUIL_LUMINANCE = 18.0


class CacheMedias:
    def __init__(self, dossier_cache: Path) -> None:
        self.racine = Path(dossier_cache) / "medias"
        self.racine.mkdir(parents=True, exist_ok=True)
        self._repli = self.racine / "repli.webp"
        if not self._repli.is_file():
            _ecrire_repli(self._repli)

    def dossier_pour(self, video: Path) -> Path:
        st = video.stat()
        cle = hashlib.sha256(f"{video.resolve()}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()
        dossier = self.racine / cle[:2] / cle
        dossier.mkdir(parents=True, exist_ok=True)
        return dossier

    def meta(self, video: Path) -> Optional[dict]:
        chemin = self.dossier_pour(video) / "meta.json"
        if not chemin.is_file():
            return None
        try:
            return json.loads(chemin.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def miniature(self, video: Path, taille: int) -> Path:
        taille = _taille_autorisee(taille)
        dossier = self.dossier_pour(video)
        cible = dossier / f"miniature-{taille}.webp"
        if cible.is_file() and (dossier / "meta.json").is_file():
            return cible
        self.generer(video)
        return cible if cible.is_file() else self._repli

    def apercu(self, video: Path) -> Path:
        dossier = self.dossier_pour(video)
        cible = dossier / "apercu.webp"
        if cible.is_file() and (dossier / "meta.json").is_file():
            return cible
        self.generer(video)
        return cible if cible.is_file() else self._repli

    def generer(self, video: Path) -> dict:
        video = Path(video)
        dossier = self.dossier_pour(video)
        meta_path = dossier / "meta.json"
        if meta_path.is_file() and all((dossier / f"miniature-{t}.webp").is_file() for t in TAILLES) \
                and (dossier / "apercu.webp").is_file():
            return json.loads(meta_path.read_text(encoding="utf-8"))
        st = video.stat()
        meta = {
            "chemin": str(video.resolve()),
            "taille": st.st_size,
            "mtime": st.st_mtime_ns,
            "repli": False,
            "erreur": None,
            "instant": None,
            "apercu": None,
        }
        try:
            duree = _duree(video)
            instant = _instant_representatif(video, duree)
            meta["instant"] = instant
            with tempfile.TemporaryDirectory(prefix="miniature_") as tmp:
                brut = Path(tmp) / "source.webp"
                _extraire_image(video, instant, brut, 640)
                for taille in TAILLES:
                    _redimensionner(brut, dossier / f"miniature-{taille}.webp", taille)
                sprite = _planche(video, duree, dossier / "apercu.webp")
                meta["apercu"] = sprite
        except Exception as exc:
            meta["repli"] = True
            meta["erreur"] = str(exc) or type(exc).__name__
            for taille in TAILLES:
                _copier(self._repli, dossier / f"miniature-{taille}.webp")
            _copier(self._repli, dossier / "apercu.webp")
            meta["apercu"] = {
                "colonnes": 1,
                "lignes": 1,
                "cases": 1,
                "largeur_case": 320,
                "hauteur_case": 180,
                "intervalle": 0,
            }
        meta_path.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        return meta

    def generer_lot(
        self,
        videos: Iterable[Path],
        parallele: int = 2,
        progression: Optional[Callable[[int, int, str], None]] = None,
        annule: Optional[Callable[[], bool]] = None,
    ) -> None:
        liste = [Path(v) for v in videos]
        total = len(liste)
        faits = 0
        if progression:
            progression(0, total, "")
        if not liste:
            return
        with ThreadPoolExecutor(max_workers=max(1, parallele)) as pool:
            futurs = {pool.submit(self.generer, v): v for v in liste}
            for futur in as_completed(futurs):
                if annule and annule():
                    break
                video = futurs[futur]
                try:
                    futur.result()
                except Exception:
                    pass
                faits += 1
                if progression:
                    progression(faits, total, str(video))


def generer_bande(video: Path, dossier_cache: Path, duree: float = 0.0) -> List[Path]:
    """Trois à cinq images : début, milieu, fin."""
    racine = Path(dossier_cache) / "bandes"
    racine.mkdir(parents=True, exist_ok=True)
    st = video.stat()
    cle = hashlib.sha256(f"{video.resolve()}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()[:20]
    dossier = racine / cle
    dossier.mkdir(parents=True, exist_ok=True)
    instants = [0.1]
    if duree > 1:
        instants = [0.05 * duree, 0.5 * duree, 0.95 * duree]
        if duree > 8:
            instants = [0.05 * duree, 0.28 * duree, 0.5 * duree, 0.72 * duree, 0.95 * duree]
    images = []
    for i, instant in enumerate(instants):
        cible = dossier / f"{i}.webp"
        if not cible.is_file():
            subprocess.run(
                ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{instant:.2f}",
                 "-i", str(video), "-frames:v", "1", "-vf", "scale=160:-2", str(cible)],
                check=False, capture_output=True,
            )
        if cible.is_file():
            images.append(cible)
    return images


def liens_media(chemin: str) -> Dict[str, object]:
    q = quote(chemin, safe="")
    return {
        "miniature": f"/api/videos/miniature?chemin={q}&taille=160",
        "miniatures": {str(t): f"/api/videos/miniature?chemin={q}&taille={t}" for t in TAILLES},
        "apercu": f"/api/videos/apercu?chemin={q}",
        "apercu_meta": f"/api/videos/apercu/meta?chemin={q}",
    }


def _taille_autorisee(taille: int) -> int:
    if taille in TAILLES:
        return taille
    return min(TAILLES, key=lambda t: abs(t - taille))


def _lancer(cmd: List[str], delai: float = 60) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=delai,
            check=False,
        )
    except FileNotFoundError:
        return subprocess.CompletedProcess(cmd, 127, b"", b"ffmpeg ou ffprobe introuvable")


def _duree(video: Path) -> float:
    r = _lancer(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                 "-of", "default=noprint_wrappers=1:nokey=1", str(video)], 30)
    if r.returncode != 0:
        raise RuntimeError("durée illisible")
    try:
        duree = float((r.stdout or b"").decode().strip() or "0")
    except ValueError as e:
        raise RuntimeError("durée illisible") from e
    if duree <= 0:
        raise RuntimeError("durée inconnue")
    return duree


def _luminance(video: Path, instant: float) -> float:
    r = _lancer([
        "ffmpeg", "-v", "error", "-ss", f"{instant:.2f}", "-i", str(video),
        "-frames:v", "1", "-vf", "scale=32:32,format=gray", "-f", "rawvideo", "pipe:1",
    ], 30)
    brut = r.stdout or b""
    if r.returncode != 0 or len(brut) < 32 * 32:
        return 0.0
    return sum(brut[:1024]) / 1024


def _instant_representatif(video: Path, duree: float) -> float:
    candidats = []
    for part in (0.12, 0.28, 0.45, 0.62):
        t = min(max(duree * part, min(1.0, duree * 0.5)), max(duree - 0.15, 0))
        candidats.append(t)
    meilleur, score = candidats[0], -1.0
    for t in candidats:
        lum = _luminance(video, t)
        if lum >= SEUIL_LUMINANCE:
            return t
        if lum > score:
            meilleur, score = t, lum
    return meilleur


def _extraire_image(video: Path, instant: float, cible: Path, largeur: int) -> None:
    r = _lancer([
        "ffmpeg", "-v", "error", "-y", "-ss", f"{instant:.2f}", "-i", str(video),
        "-frames:v", "1", "-vf", f"scale={largeur}:-2", "-c:v", "libwebp", "-quality", "80",
        str(cible),
    ], 45)
    if r.returncode != 0 or not cible.is_file() or cible.stat().st_size == 0:
        raise RuntimeError("image représentative illisible")


def _redimensionner(source: Path, cible: Path, largeur: int) -> None:
    r = _lancer([
        "ffmpeg", "-v", "error", "-y", "-i", str(source),
        "-vf", f"scale={largeur}:-2", "-c:v", "libwebp", "-quality", "78", str(cible),
    ], 30)
    if r.returncode != 0 or not cible.is_file():
        raise RuntimeError(f"miniature {largeur} impossible")


def _planche(video: Path, duree: float, cible: Path) -> dict:
    debut = min(max(duree * 0.08, 0.2), max(duree - 0.2, 0))
    utile = max(duree - debut, 0.4)
    fps = NB_CASES / utile
    lignes = (NB_CASES + COLONNES - 1) // COLONNES
    r = _lancer([
        "ffmpeg", "-v", "error", "-y", "-ss", f"{debut:.2f}", "-i", str(video),
        "-vf", f"fps={fps:.4f},scale={LARGEUR_CASE}:-2,tile={COLONNES}x{lignes}",
        "-frames:v", "1", "-c:v", "libwebp", "-quality", "72", str(cible),
    ], 60)
    if r.returncode != 0 or not cible.is_file():
        raise RuntimeError("planche d'aperçu impossible")
    hauteur = _hauteur_webp(cible) // lignes if lignes else 90
    return {
        "colonnes": COLONNES,
        "lignes": lignes,
        "cases": NB_CASES,
        "largeur_case": LARGEUR_CASE,
        "hauteur_case": hauteur,
        "intervalle": round(utile / NB_CASES, 3),
        "debut": round(debut, 3),
    }


def _hauteur_webp(chemin: Path) -> int:
    r = _lancer(["ffprobe", "-v", "error", "-select_streams", "v:0",
                 "-show_entries", "stream=height", "-of", "csv=p=0", str(chemin)], 15)
    try:
        return int((r.stdout or b"").decode().strip() or "180")
    except ValueError:
        return 180


def _ecrire_repli(cible: Path) -> None:
    r = _lancer([
        "ffmpeg", "-v", "error", "-y", "-f", "lavfi",
        "-i", "color=c=0x3a3a3a:s=320x180", "-frames:v", "1",
        "-c:v", "libwebp", str(cible),
    ], 15)
    if r.returncode != 0 or not cible.is_file():
        cible.write_bytes(b"")


def _copier(source: Path, cible: Path) -> None:
    cible.write_bytes(source.read_bytes() if source.is_file() else b"")


def videos_du_resultat(resultat) -> List[Path]:
    data = resultat.to_dict()
    chemins = []
    if data["type"] == "analyse":
        chemins = [v["chemin"] for v in data["videos"]]
    else:
        chemins = [v["chemin"] for v in data["seulement_a"] + data["seulement_b"]]
        chemins += [d["video"]["chemin"] for d in data["deja"]]
        chemins += [d["video"]["chemin"] for d in data["a_verifier"]]
    vus = []
    deja = set()
    for c in chemins:
        if c not in deja:
            deja.add(c)
            vus.append(Path(c))
    return vus
