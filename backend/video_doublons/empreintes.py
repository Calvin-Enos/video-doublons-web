"""Extraction des empreintes sonores (Chromaprint) et visuelles (dHash des images clés)."""

from __future__ import annotations

import json
import os
import re
import tempfile
import time
from pathlib import Path
from typing import Tuple

import numpy as np

from .constantes import (
    COTE,
    FFMPEG_DEBIT_MIN,
    FFMPEG_DELAI_MIN,
    LECTURE_ANTICIPEE_MAX,
    PAS_SON,
    TAILLE_IMAGE,
)
from .contexte import AnalyseAnnulee, Contexte, lancer
from .modeles import Video

RE_TEMPS = re.compile(rb"^\[Parsed_showinfo[^\n]*? pts_time:\s*(-?[\d.]+)", re.M)


def _en_images(vignettes) -> np.ndarray:
    if isinstance(vignettes, np.ndarray):
        return vignettes.reshape(-1, COTE, COTE)
    if isinstance(vignettes, (bytes, bytearray, memoryview)):
        vignettes = [vignettes]
    brut = b"".join(bytes(v[:TAILLE_IMAGE]) for v in vignettes)
    return np.frombuffer(brut, np.uint8).reshape(-1, COTE, COTE)


def grilles(images: np.ndarray, bords, w: int, h: int) -> np.ndarray:
    haut, bas, gauche, droite = (int(x) for x in bords)
    xs = [gauche + (droite - gauche) * i // w for i in range(w + 1)]
    ys = [haut + (bas - haut) * i // h for i in range(h + 1)]
    x0, y0 = np.array(xs[:-1]), np.array(ys[:-1])
    x1, y1 = np.maximum(np.array(xs[1:]), x0 + 1), np.maximum(np.array(ys[1:]), y0 + 1)
    aires = (y1 - y0)[:, None] * (x1 - x0)[None, :]
    if droite - gauche >= w and bas - haut >= h:
        zone = images[:, haut:bas, gauche:droite]
        lignes = np.add.reduceat(zone, y0 - haut, axis=1, dtype=np.int32)
        return np.add.reduceat(lignes, x0 - gauche, axis=2, dtype=np.int32) / aires
    integrale = np.zeros((len(images), COTE + 1, COTE + 1), np.int64)
    integrale[:, 1:, 1:] = images.astype(np.int64).cumsum(1).cumsum(2)
    sommes = (integrale[:, y1[:, None], x1] - integrale[:, y0[:, None], x1]
              - integrale[:, y1[:, None], x0] + integrale[:, y0[:, None], x0])
    return sommes / aires


def reduire(vignette: bytes, bords, w: int, h: int) -> np.ndarray:
    return grilles(_en_images(vignette), bords, w, h)[0].ravel()


def hash_images(images, bords) -> np.ndarray:
    images = _en_images(images)
    if not len(images):
        return np.zeros(0, np.uint64)
    g = grilles(images, bords, 9, 8)
    bits = (g[:, :, :8] > g[:, :, 1:]).reshape(len(g), 64)
    h = np.ascontiguousarray(np.packbits(bits, axis=1)).view(">u8").ravel().astype(np.uint64)
    plat = g.reshape(len(g), -1)
    h[plat.max(1) - plat.min(1) < 12] = 0
    return h


def hash_image(vignette: bytes, bords) -> int:
    return int(hash_images(vignette, bords)[0])


def trouver_bords(vignettes) -> Tuple[int, int, int, int]:
    images = _en_images(vignettes)
    if not len(images):
        return 0, COTE, 0, COTE
    utiles = images[images.reshape(len(images), -1).max(1) > 40]
    if len(utiles) > 200:
        utiles = utiles[::len(utiles) // 200]
    if not len(utiles):
        return 0, COTE, 0, COTE
    lignes = (utiles.max(axis=2) <= 20).sum(0)
    colonnes = (utiles.max(axis=1) <= 20).sum(0)

    def zone(noirs):
        a, b = 0, COTE
        while a < COTE and noirs[a] >= 0.9 * len(utiles):
            a += 1
        while b > a and noirs[b - 1] >= 0.9 * len(utiles):
            b -= 1
        return (a, b) if b - a >= COTE * 0.4 else (0, COTE)

    (h, b), (g, d) = zone(lignes), zone(colonnes)
    return int(h), int(b), int(g), int(d)


def empreinte(ctx: Contexte, v: Video) -> str:
    """Remplit v en une seule lecture du fichier. Retourne "" ou la raison de l'échec."""
    code, out, _ = lancer(ctx, ["ffprobe", "-v", "error", "-show_entries",
                                "format=duration:stream=codec_type,codec_name,width,height,duration"
                                ":stream_disposition=attached_pic", "-of", "json", str(v.chemin)], 60)
    try:
        data = json.loads(out.decode("utf-8", "replace")) if code == 0 else {}
    except ValueError:
        data = {}
    pistes = data.get("streams", [])
    video = next((s for s in pistes if s.get("codec_type") == "video"
                  and not s.get("disposition", {}).get("attached_pic")), None)
    if not video:
        return "délai dépassé (ffprobe)" if code == -1 else "fichier abîmé ou pas une vidéo"
    a_du_son = any(s.get("codec_type") == "audio" for s in pistes) and ctx.chromaprint
    for s in [data.get("format", {})] + pistes:
        try:
            v.duree = float(s["duration"])
            break
        except (KeyError, ValueError, TypeError):
            pass
    v.codec = video.get("codec_name", "?")
    v.largeur, v.hauteur = int(video.get("width") or 0), int(video.get("height") or 0)

    with tempfile.TemporaryDirectory(prefix="doublons_", ignore_cleanup_errors=True) as tmp:
        fichier_son = os.path.join(tmp, "son.bin")
        cmd = ["ffmpeg", "-hide_banner", "-nostats", "-loglevel", "info", "-threads", "1",
               "-skip_frame", "nokey", "-i", str(v.chemin), "-map", "0:V:0", "-vf",
               "select='isnan(prev_selected_t)+gte(t-prev_selected_t,1)',"
               f"scale={COTE}:{COTE}:flags=area,format=gray,showinfo=checksum=0",
               "-fps_mode", "passthrough", "-f", "rawvideo", "pipe:1"]
        if a_du_son:
            cmd += ["-map", "0:a:0", "-af", "aresample=async=1:first_pts=0", "-ac", "1", "-ar", "11025",
                    "-f", "chromaprint", "-fp_format", "raw", fichier_son]
        code, out, err = lancer(ctx, cmd, max(FFMPEG_DELAI_MIN, v.taille / FFMPEG_DEBIT_MIN))
        try:
            brut = Path(fichier_son).read_bytes()
        except OSError:
            brut = b""
    if code == -1:
        return "délai dépassé : ffmpeg ne répondait plus"
    v.son = np.frombuffer(brut, np.uint32, count=len(brut) // 4).copy()
    n = len(out) // TAILLE_IMAGE
    temps = [float(t) for t in RE_TEMPS.findall(err)][:n]
    if not temps:
        return "aucune image lisible" + (f" (ffmpeg code {code})" if code else "")
    images = np.frombuffer(out, np.uint8, count=n * TAILLE_IMAGE).reshape(n, COTE, COTE)
    v.bords = trouver_bords(images)
    v.temps = np.array(temps, np.float64)
    v.hashs = hash_images(images[:len(temps)], v.bords)
    if not v.duree:
        v.duree = max(temps[-1], len(v.son) * PAS_SON)
    if v.duree <= 0:
        return "durée inconnue"
    if code != 0 and temps[-1] < v.duree - max(30.0, 0.1 * v.duree):
        from .modeles import formater_duree
        return f"lecture interrompue à {formater_duree(temps[-1])} (ffmpeg code {code})"
    return ""


def lire_et_analyser(ctx: Contexte, v: Video) -> str:
    if ctx.ssd:
        debut = time.monotonic()
        raison = empreinte(ctx, v)
        v.secondes = time.monotonic() - debut
        return raison
    with ctx.disque:
        debut = time.monotonic()
        if v.taille > LECTURE_ANTICIPEE_MAX:
            raison = empreinte(ctx, v)
            v.secondes = time.monotonic() - debut
            return raison
        try:
            with open(v.chemin, "rb", buffering=0) as fh:
                while fh.read(4 * 1024 ** 2):
                    if ctx.annulation.est_annulee():
                        raise AnalyseAnnulee("analyse annulée")
        except OSError:
            pass
    raison = empreinte(ctx, v)
    v.secondes = time.monotonic() - debut
    return raison
