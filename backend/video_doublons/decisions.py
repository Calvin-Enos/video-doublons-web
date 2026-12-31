"""Décisions persistées : groupe ignoré, vidéo retirée, original choisi."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Dict, List


class Decisions:
    def __init__(self, dossier_cache: Path) -> None:
        self.dossier = Path(dossier_cache)
        self.dossier.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.dossier / "decisions.db", check_same_thread=False)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS decisions ("
            "dossier TEXT, cle TEXT, genre TEXT, valeur TEXT, PRIMARY KEY (dossier, cle, genre))"
        )
        self.db.commit()

    def _poser(self, dossier: str, cle: str, genre: str, valeur: str) -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO decisions (dossier, cle, genre, valeur) VALUES (?, ?, ?, ?)",
            (dossier, cle, genre, valeur),
        )
        self.db.commit()

    def ignorer(self, dossier: str, groupe: str) -> None:
        self._poser(dossier, groupe, "ignore", "1")

    def retirer(self, dossier: str, groupe: str, chemin: str) -> None:
        actuels = self.retires(dossier, groupe)
        if chemin not in actuels:
            actuels.append(chemin)
        self._poser(dossier, groupe, "retires", json.dumps(actuels, ensure_ascii=False))

    def choisir(self, dossier: str, groupe: str, chemin: str) -> None:
        self._poser(dossier, groupe, "conserve", chemin)

    def ignores(self, dossier: str) -> List[str]:
        rows = self.db.execute(
            "SELECT cle FROM decisions WHERE dossier = ? AND genre = 'ignore'", (dossier,)
        ).fetchall()
        return [r[0] for r in rows]

    def retires(self, dossier: str, groupe: str) -> List[str]:
        row = self.db.execute(
            "SELECT valeur FROM decisions WHERE dossier = ? AND cle = ? AND genre = 'retires'",
            (dossier, groupe),
        ).fetchone()
        return json.loads(row[0]) if row else []

    def conserves(self, dossier: str) -> Dict[str, str]:
        rows = self.db.execute(
            "SELECT cle, valeur FROM decisions WHERE dossier = ? AND genre = 'conserve'", (dossier,)
        ).fetchall()
        return {cle: valeur for cle, valeur in rows}

    def fermer(self) -> None:
        self.db.close()
