"""Cache SQLite des empreintes, format identique à l'outil console."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np

from .constantes import VERSION_EMPREINTE
from .contexte import Contexte
from .modeles import Video


class Cache:
    """Empreintes mémorisées dans une base SQLite, enregistrées au fur et à mesure."""

    def __init__(self, dossier: Path):
        self.dossier = Path(dossier)
        self.db = None
        try:
            self.dossier.mkdir(parents=True, exist_ok=True)
            self.db = sqlite3.connect(self.dossier / "empreintes.db", timeout=10)
            try:
                self.db.execute("PRAGMA journal_mode=WAL")
                self.db.execute("PRAGMA synchronous=NORMAL")
            except sqlite3.Error:
                pass
            self.db.execute("CREATE TABLE IF NOT EXISTS empreintes (chemin TEXT PRIMARY KEY, taille INTEGER, "
                            "mtime INTEGER, version INTEGER, infos TEXT, son BLOB, temps BLOB, hashs BLOB)")
            self.db.execute("CREATE TABLE IF NOT EXISTS reperes (chemin TEXT, instant REAL, image BLOB, "
                            "PRIMARY KEY (chemin, instant))")
            self.db.execute("CREATE INDEX IF NOT EXISTS par_fichier ON empreintes (taille, mtime)")
        except (OSError, sqlite3.Error):
            self.db = None

    def lire(self, v: Video) -> bool:
        if not self.db:
            return False
        try:
            r = self.db.execute("SELECT infos, son, temps, hashs, chemin FROM empreintes WHERE taille=? "
                                "AND mtime=? AND version=? ORDER BY chemin=? DESC LIMIT 1",
                                (v.taille, v.mtime, VERSION_EMPREINTE, str(v.chemin))).fetchone()
            if not r:
                return False
            duree, largeur_, hauteur, codec, bords = json.loads(r[0])
            son = np.frombuffer(r[1], np.uint32).copy()
            temps = np.frombuffer(r[2], np.float64).copy()
            hashs = np.frombuffer(r[3], np.uint64).copy()
            if not len(temps) or len(temps) != len(hashs):
                return False
            v.duree, v.largeur, v.hauteur, v.codec, v.bords = duree, largeur_, hauteur, codec, tuple(bords)
            v.son, v.temps, v.hashs, v.memo = son, temps, hashs, r[4]
            return True
        except (sqlite3.Error, ValueError, TypeError):
            return False

    def ecrire(self, v: Video) -> None:
        v.memo = str(v.chemin)
        if not self.db:
            return
        try:
            with self.db:
                self.db.execute("DELETE FROM reperes WHERE chemin=?", (str(v.chemin),))
                self.db.execute("INSERT OR REPLACE INTO empreintes VALUES (?,?,?,?,?,?,?,?)",
                                (str(v.chemin), v.taille, v.mtime, VERSION_EMPREINTE,
                                 json.dumps([v.duree, v.largeur, v.hauteur, v.codec, list(v.bords)]),
                                 np.ascontiguousarray(v.son, np.uint32).tobytes(),
                                 np.ascontiguousarray(v.temps, np.float64).tobytes(),
                                 np.ascontiguousarray(v.hashs, np.uint64).tobytes()))
        except sqlite3.Error:
            pass

    def lire_reperes(self, ctx: Contexte, videos: List[Video]) -> None:
        try:
            for v in videos if self.db else ():
                for t, image in self.db.execute("SELECT instant, image FROM reperes WHERE chemin=?",
                                                (v.memo,)):
                    ctx.reperes[v.chemin, t] = np.frombuffer(image, np.float64).copy()
        except (sqlite3.Error, ValueError, TypeError):
            pass

    def ecrire_reperes(self, ctx: Contexte, videos: List[Video], connus: set) -> None:
        memo = {v.chemin: v.memo for v in videos}
        try:
            if self.db:
                with self.db:
                    self.db.executemany("INSERT OR REPLACE INTO reperes VALUES (?,?,?)",
                                        [(memo[c], t, np.asarray(g, np.float64).tobytes())
                                         for (c, t), g in list(ctx.reperes.items())
                                         if g is not None and (c, t) not in connus and memo.get(c)])
        except sqlite3.Error:
            pass

    def fermer(self) -> None:
        if self.db:
            self.db.close()
            self.db = None


def _fichiers_cache(dossier: Path) -> List[Path]:
    base = Path(dossier) / "empreintes.db"
    return [base, base.with_name(base.name + "-wal"), base.with_name(base.name + "-shm")]


def _poids_cache(dossier: Path) -> int:
    return sum(p.stat().st_size for p in _fichiers_cache(dossier) if p.is_file())


def _compacter(db: sqlite3.Connection) -> None:
    db.execute("VACUUM")
    try:
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    except sqlite3.Error:
        pass


def _disque_present(p: Path) -> bool:
    return not p.anchor or Path(p.anchor).exists()


def nettoyer_cache(dossier: Optional[Path] = None) -> Dict[str, int]:
    from .constantes import dossier_cache_defaut
    dossier = Path(dossier) if dossier else dossier_cache_defaut()
    res = {"verifiees": 0, "supprimees": 0, "disque_absent": 0, "reperes": 0, "avant": 0, "apres": 0}
    if not _fichiers_cache(dossier)[0].is_file():
        return res
    res["avant"] = _poids_cache(dossier)
    cache = Cache(dossier)
    if not cache.db:
        raise sqlite3.OperationalError("cache illisible")
    try:
        db = cache.db
        perimees = []
        lignes = db.execute("SELECT chemin, taille, mtime FROM empreintes").fetchall()
        for chemin, taille, mtime in lignes:
            p = Path(chemin)
            if not _disque_present(p):
                res["disque_absent"] += 1
                continue
            try:
                st = p.stat()
                valide = p.is_file() and (st.st_size, st.st_mtime_ns) == (taille, mtime)
            except OSError:
                valide = False
            if not valide:
                perimees.append((chemin,))
        res["verifiees"] = len(lignes)
        with db:
            db.executemany("DELETE FROM empreintes WHERE chemin=?", perimees)
            res["reperes"] = db.execute(
                "DELETE FROM reperes WHERE chemin NOT IN (SELECT chemin FROM empreintes)").rowcount
        res["supprimees"] = len(perimees)
        _compacter(db)
    finally:
        cache.fermer()
    res["apres"] = _poids_cache(dossier)
    return res


def vider_cache(dossier: Optional[Path] = None) -> Dict[str, int]:
    from .constantes import dossier_cache_defaut
    dossier = Path(dossier) if dossier else dossier_cache_defaut()
    res = {"empreintes": 0, "reperes": 0, "avant": 0, "apres": 0}
    if not _fichiers_cache(dossier)[0].is_file():
        return res
    res["avant"] = _poids_cache(dossier)
    cache = Cache(dossier)
    if not cache.db:
        raise sqlite3.OperationalError("cache illisible")
    try:
        with cache.db:
            res["empreintes"] = cache.db.execute("DELETE FROM empreintes").rowcount
            res["reperes"] = cache.db.execute("DELETE FROM reperes").rowcount
        _compacter(cache.db)
    finally:
        cache.fermer()
    res["apres"] = _poids_cache(dossier)
    return res


def compter_empreintes(dossier: Path) -> int:
    base = Path(dossier) / "empreintes.db"
    if not base.is_file():
        return 0
    try:
        db = sqlite3.connect(base.as_uri() + "?mode=ro", uri=True, timeout=1)
        try:
            return int(db.execute("SELECT COUNT(*) FROM empreintes").fetchone()[0])
        finally:
            db.close()
    except sqlite3.Error:
        return 0
