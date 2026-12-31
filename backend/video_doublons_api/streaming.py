"""Streaming vidéo avec requêtes HTTP Range."""

from __future__ import annotations

from pathlib import Path
from typing import Iterator, Optional, Tuple

from fastapi import HTTPException, Request
from fastapi.responses import Response, StreamingResponse

MIME = {
    ".mp4": "video/mp4",
    ".m4v": "video/mp4",
    ".webm": "video/webm",
    ".mkv": "video/x-matroska",
    ".avi": "video/x-msvideo",
    ".mov": "video/quicktime",
    ".wmv": "video/x-ms-wmv",
    ".flv": "video/x-flv",
    ".mpg": "video/mpeg",
    ".mpeg": "video/mpeg",
    ".ts": "video/mp2t",
    ".m2ts": "video/mp2t",
    ".vob": "video/mpeg",
}

TAILLE_BLOC = 1024 * 1024


def type_mime(chemin: Path) -> str:
    return MIME.get(chemin.suffix.lower(), "application/octet-stream")


def _parser_range(entete: Optional[str], taille: int) -> Optional[Tuple[int, int]]:
    if not entete:
        return None
    if not entete.startswith("bytes="):
        raise HTTPException(status_code=416, detail="unité Range non prise en charge")
    spec = entete[6:].split(",")[0].strip()
    if "-" not in spec:
        raise HTTPException(status_code=416, detail="Range invalide")
    debut_s, fin_s = spec.split("-", 1)
    try:
        if debut_s == "":
            suffixe = int(fin_s)
            if suffixe <= 0:
                raise ValueError
            debut = max(taille - suffixe, 0)
            fin = taille - 1
        else:
            debut = int(debut_s)
            fin = int(fin_s) if fin_s else taille - 1
    except ValueError as e:
        raise HTTPException(status_code=416, detail="Range invalide") from e
    if debut >= taille or debut < 0 or fin < debut:
        raise HTTPException(
            status_code=416,
            detail="Range hors limites",
            headers={"Content-Range": f"bytes */{taille}"},
        )
    fin = min(fin, taille - 1)
    return debut, fin


def _lire(chemin: Path, debut: int, fin: int) -> Iterator[bytes]:
    restant = fin - debut + 1
    with open(chemin, "rb") as fh:
        fh.seek(debut)
        while restant > 0:
            bloc = fh.read(min(TAILLE_BLOC, restant))
            if not bloc:
                break
            restant -= len(bloc)
            yield bloc


def reponse_video(chemin: Path, request: Request) -> Response:
    taille = chemin.stat().st_size
    mime = type_mime(chemin)
    plage = _parser_range(request.headers.get("range"), taille)
    commun = {
        "Accept-Ranges": "bytes",
        "Content-Type": mime,
        "Content-Disposition": f'inline; filename="{chemin.name}"',
    }
    if plage is None:
        return StreamingResponse(
            _lire(chemin, 0, max(taille - 1, 0)) if taille else iter(()),
            status_code=200,
            media_type=mime,
            headers={**commun, "Content-Length": str(taille)},
        )
    debut, fin = plage
    longueur = fin - debut + 1
    return StreamingResponse(
        _lire(chemin, debut, fin),
        status_code=206,
        media_type=mime,
        headers={
            **commun,
            "Content-Length": str(longueur),
            "Content-Range": f"bytes {debut}-{fin}/{taille}",
        },
    )
