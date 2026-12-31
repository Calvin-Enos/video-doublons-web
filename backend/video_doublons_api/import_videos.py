"""Import de vidéos : morceaux avec reprise, URL directes, contrôle SSRF et ffprobe."""

from __future__ import annotations

import ipaddress
import json
import os
import re
import socket
import subprocess
import threading
import uuid
from dataclasses import dataclass, field
from datetime import date
from email.message import Message
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from fastapi import HTTPException

from video_doublons.constantes import DOSSIER_DOUBLONS, EXT_VIDEOS

from .chemins import CheminRefuse, chemin_lisible, racines_resolues, resoudre_autorise

TAILLE_MORCEAU = 8 * 1024 * 1024
_NOM_SUR = re.compile(r"[^\w.\- ()\[\]]+", re.UNICODE)


def _privees_autorisees() -> bool:
    return os.environ.get("VIDEO_DOUBLONS_IMPORT_URL_PRIVEES", "").strip() in {"1", "true", "oui"}


def nettoyer_nom(brut: str) -> str:
    nom = Path(str(brut).replace("\\", "/")).name.strip().strip(".")
    nom = _NOM_SUR.sub("_", nom).strip(" ._")
    if not nom or nom in {".", ".."}:
        raise HTTPException(status_code=400, detail="nom de fichier invalide")
    return nom[:180]


def nettoyer_relatif(brut: str) -> Path:
    texte = str(brut or "").replace("\\", "/").strip("/")
    if not texte:
        return Path()
    morceaux = []
    for part in texte.split("/"):
        if part in {"", "."}:
            continue
        if part == ".." or part == DOSSIER_DOUBLONS:
            raise CheminRefuse("chemin d'import refusé")
        morceaux.append(nettoyer_nom(part) if "." in part and part == texte.split("/")[-1] else _segment(part))
    return Path(*morceaux) if morceaux else Path()


def _segment(brut: str) -> str:
    nom = _NOM_SUR.sub("_", brut.strip()).strip(" ._")
    if not nom or nom in {".", ".."} or nom == DOSSIER_DOUBLONS:
        raise CheminRefuse("chemin d'import refusé")
    return nom[:120]


def extension_video(nom: str) -> bool:
    return Path(nom).suffix.lower() in EXT_VIDEOS


def chemin_libre(cible: Path) -> Path:
    if not cible.exists():
        return cible
    k = 2
    while True:
        candidat = cible.with_name(f"{cible.stem} ({k}){cible.suffix}")
        if not candidat.exists():
            return candidat
        k += 1


def verifier_video(chemin: Path, nom: Optional[str] = None) -> None:
    if not extension_video(nom or chemin.name):
        raise HTTPException(status_code=400, detail="extension vidéo non reconnue")
    try:
        proc = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(chemin)],
            capture_output=True, text=True, timeout=30, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        raise HTTPException(status_code=400, detail=f"vérification vidéo impossible ({e})") from e
    if proc.returncode != 0 or "video" not in (proc.stdout or "").lower():
        raise HTTPException(status_code=400, detail="le fichier n'est pas une vidéo lisible")


def ip_refusee(ip: ipaddress._BaseAddress, privees: bool) -> bool:
    if privees:
        return False
    return bool(
        ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast
        or ip.is_reserved or ip.is_unspecified
    )


def verifier_url_sure(url: str, privees: Optional[bool] = None) -> str:
    privees = _privees_autorisees() if privees is None else privees
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise HTTPException(status_code=400, detail="seules les URL HTTP(S) directes sont acceptées")
    hote = parsed.hostname.strip(".").lower()
    if hote in {"localhost", "localhost.localdomain"} and not privees:
        raise HTTPException(status_code=400, detail="URL locale refusée")
    try:
        infos = socket.getaddrinfo(hote, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
    except socket.gaierror as e:
        raise HTTPException(status_code=400, detail=f"hôte introuvable : {hote}") from e
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip_refusee(ip, privees):
            raise HTTPException(status_code=400, detail="URL vers une adresse privée ou locale refusée")
    return url


def nom_depuis_reponse(url: str, disposition: str, content_type: str) -> str:
    nom = ""
    if disposition:
        msg = Message()
        msg["content-disposition"] = disposition
        nom = msg.get_filename() or ""
    if not nom:
        nom = unquote(Path(urlparse(url).path).name)
    nom = nettoyer_nom(nom or "video.mp4")
    if not extension_video(nom):
        type_ok = (content_type or "").split(";")[0].strip().lower().startswith("video/")
        if not type_ok:
            raise HTTPException(status_code=400, detail="le lien ne pointe pas vers une vidéo")
        if not Path(nom).suffix:
            nom += ".mp4"
    return nom


class _RedirectionsLimitees(HTTPRedirectHandler):
    def __init__(self, maximum: int, privees: bool) -> None:
        super().__init__()
        self.maximum = maximum
        self.privees = privees
        self.vues = 0

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.vues += 1
        if self.vues > self.maximum:
            raise HTTPException(status_code=400, detail="trop de redirections")
        verifier_url_sure(newurl, self.privees)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


@dataclass
class SessionImport:
    id: str
    nom: str
    taille: int
    relatif: str
    racine: Path
    dossier: Path
    partiel: Path
    offset: int = 0
    statut: str = "en_cours"


@dataclass
class JobUrl:
    id: str
    statut: str = "en_cours"
    evenements: List[Dict[str, Any]] = field(default_factory=list)
    fichiers: List[Dict[str, Any]] = field(default_factory=list)
    erreur: str = ""


class MagasinImports:
    def __init__(self, cache: Path, racines: List[Path], taille_max: int, dossier_import: str,
                 timeout: float, redirections: int) -> None:
        self.cache = Path(cache) / "imports"
        self.cache.mkdir(parents=True, exist_ok=True)
        self.racines = racines
        self.taille_max = taille_max
        self.dossier_import = dossier_import.strip("/\\") or "imports"
        self.timeout = timeout
        self.redirections = redirections
        self.sessions: Dict[str, SessionImport] = {}
        self.jobs: Dict[str, JobUrl] = {}
        self._lock = threading.Lock()

    def dossier_destination(self, racine_brute: Optional[str]) -> tuple[Path, Path]:
        autorisees = racines_resolues(self.racines)
        if not autorisees:
            raise CheminRefuse("aucune racine autorisée n'est configurée (VIDEO_DOUBLONS_RACINES)")
        racine = resoudre_autorise(racine_brute, self.racines, doit_exister=True) if racine_brute else autorisees[0]
        if racine not in autorisees:
            raise HTTPException(status_code=400, detail="la destination doit être une racine autorisée")
        dossier = racine / self.dossier_import / date.today().isoformat()
        if DOSSIER_DOUBLONS in dossier.parts:
            raise CheminRefuse("écriture interdite dans _doublons")
        dossier.mkdir(parents=True, exist_ok=True)
        return racine, dossier

    def creer(self, nom: str, taille: int, racine: Optional[str], relatif: str = "") -> SessionImport:
        if taille <= 0:
            raise HTTPException(status_code=400, detail="taille de fichier invalide")
        if taille > self.taille_max:
            raise HTTPException(status_code=413, detail="fichier trop volumineux")
        nom = nettoyer_nom(nom)
        if not extension_video(nom):
            raise HTTPException(status_code=400, detail="extension vidéo non reconnue")
        racine_ok, dossier = self.dossier_destination(racine)
        relatif_ok = nettoyer_relatif(relatif)
        ident = uuid.uuid4().hex
        partiel = self.cache / f"{ident}.partiel"
        partiel.write_bytes(b"")
        session = SessionImport(ident, nom, taille, str(relatif_ok).replace("\\", "/"), racine_ok, dossier, partiel)
        with self._lock:
            self.sessions[ident] = session
        self._sauver(session)
        return session

    def obtenir(self, ident: str) -> SessionImport:
        session = self.sessions.get(ident)
        if session is None:
            meta = self.cache / f"{ident}.json"
            if meta.is_file():
                session = self._charger(ident)
                self.sessions[ident] = session
        if session is None:
            raise HTTPException(status_code=404, detail="import introuvable")
        return session

    def ecrire(self, ident: str, offset: int, donnees: bytes) -> SessionImport:
        session = self.obtenir(ident)
        if session.statut != "en_cours":
            raise HTTPException(status_code=409, detail="import déjà terminé ou annulé")
        if offset != session.offset:
            raise HTTPException(status_code=409, detail=f"offset attendu : {session.offset}")
        if session.offset + len(donnees) > session.taille or session.offset + len(donnees) > self.taille_max:
            raise HTTPException(status_code=413, detail="fichier trop volumineux")
        with session.partiel.open("ab") as fh:
            fh.write(donnees)
        session.offset += len(donnees)
        self._sauver(session)
        return session

    def terminer(self, ident: str) -> Dict[str, Any]:
        session = self.obtenir(ident)
        if session.offset != session.taille:
            raise HTTPException(status_code=409, detail="import incomplet")
        try:
            verifier_video(session.partiel, session.nom)
            cible_dir = session.dossier / Path(session.relatif).parent if session.relatif else session.dossier
            if session.relatif and Path(session.relatif).name:
                cible_dir = session.dossier / Path(session.relatif).parent
            cible_dir.mkdir(parents=True, exist_ok=True)
            if DOSSIER_DOUBLONS in cible_dir.resolve().parts:
                raise CheminRefuse("écriture interdite dans _doublons")
            cible = chemin_libre(cible_dir / session.nom)
            os.replace(session.partiel, cible)
        except Exception:
            session.partiel.unlink(missing_ok=True)
            session.statut = "erreur"
            self._sauver(session)
            raise
        session.statut = "termine"
        self._sauver(session)
        return {"fichier": chemin_lisible(cible), "dossier": chemin_lisible(session.dossier)}

    def annuler(self, ident: str) -> None:
        session = self.obtenir(ident)
        session.partiel.unlink(missing_ok=True)
        session.statut = "annule"
        self._sauver(session)

    def lancer_urls(self, urls: Iterable[str], racine: Optional[str]) -> JobUrl:
        liste = [u.strip() for u in urls if u and u.strip()]
        if not liste:
            raise HTTPException(status_code=400, detail="aucune URL")
        for url in liste:
            verifier_url_sure(url)
        job = JobUrl(uuid.uuid4().hex)
        self.jobs[job.id] = job
        threading.Thread(target=self._telecharger, args=(job, liste, racine), daemon=True).start()
        return job

    def _telecharger(self, job: JobUrl, urls: List[str], racine: Optional[str]) -> None:
        try:
            _, dossier = self.dossier_destination(racine)
            for index, url in enumerate(urls, start=1):
                self._un_url(job, url, dossier, index, len(urls))
            job.statut = "termine"
            job.evenements.append({"type": "fin", "donnees": {"statut": "termine", "fichiers": job.fichiers}})
        except Exception as e:
            job.statut = "erreur"
            job.erreur = str(e)
            job.evenements.append({"type": "fin", "donnees": {"statut": "erreur", "erreur": job.erreur}})

    def _un_url(self, job: JobUrl, url: str, dossier: Path, index: int, total: int) -> None:
        privees = _privees_autorisees()
        verifier_url_sure(url, privees)
        handler = _RedirectionsLimitees(self.redirections, privees)
        opener = build_opener(handler)
        req = Request(url, headers={"User-Agent": "video-doublons-web"})
        try:
            reponse = opener.open(req, timeout=self.timeout)
        except HTTPException:
            raise
        except (HTTPError, URLError, TimeoutError, OSError) as e:
            raise HTTPException(status_code=400, detail=f"téléchargement impossible : {e}") from e
        with reponse:
            final = reponse.geturl()
            verifier_url_sure(final, privees)
            taille = int(reponse.headers.get("Content-Length") or 0)
            if taille > self.taille_max:
                raise HTTPException(status_code=413, detail="fichier trop volumineux")
            nom = nom_depuis_reponse(final, reponse.headers.get("Content-Disposition") or "", reponse.headers.get("Content-Type") or "")
            partiel = self.cache / f"{job.id}-{index}.partiel"
            recu = 0
            with partiel.open("wb") as fh:
                while True:
                    bloc = reponse.read(1024 * 256)
                    if not bloc:
                        break
                    recu += len(bloc)
                    if recu > self.taille_max:
                        partiel.unlink(missing_ok=True)
                        raise HTTPException(status_code=413, detail="fichier trop volumineux")
                    fh.write(bloc)
                    job.evenements.append({"type": "progression", "donnees": {
                        "url": url, "nom": nom, "actuel": recu, "total": taille or recu,
                        "fichier": index, "nb": total,
                    }})
            try:
                verifier_video(partiel, nom)
                cible = chemin_libre(dossier / nom)
                os.replace(partiel, cible)
            except Exception:
                partiel.unlink(missing_ok=True)
                raise
            job.fichiers.append(chemin_lisible(cible))

    def _sauver(self, session: SessionImport) -> None:
        meta = self.cache / f"{session.id}.json"
        meta.write_text(json.dumps({
            "id": session.id, "nom": session.nom, "taille": session.taille, "relatif": session.relatif,
            "racine": str(session.racine), "dossier": str(session.dossier), "partiel": str(session.partiel),
            "offset": session.offset, "statut": session.statut,
        }), encoding="utf-8")

    def _charger(self, ident: str) -> SessionImport:
        data = json.loads((self.cache / f"{ident}.json").read_text(encoding="utf-8"))
        partiel = Path(data["partiel"])
        offset = partiel.stat().st_size if partiel.exists() else 0
        return SessionImport(
            data["id"], data["nom"], int(data["taille"]), data.get("relatif") or "",
            Path(data["racine"]), Path(data["dossier"]), partiel, offset, data.get("statut") or "en_cours",
        )
