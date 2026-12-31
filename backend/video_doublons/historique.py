"""Historique des rangements, pour annuler un lot."""

from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List

from .modeles import Deplacement, JournalRangement


class Historique:
    def __init__(self, dossier_cache: Path) -> None:
        self.dossier = Path(dossier_cache) / "rangements"
        self.dossier.mkdir(parents=True, exist_ok=True)

    def ajouter(self, journal: JournalRangement) -> str:
        ident = uuid.uuid4().hex
        data = journal.to_dict()
        data["id"] = ident
        data["quand"] = time.time()
        data["annule"] = False
        (self.dossier / f"{ident}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return ident

    def lister(self) -> List[Dict[str, Any]]:
        lots = []
        for fichier in sorted(self.dossier.glob("*.json"), reverse=True):
            lots.append(json.loads(fichier.read_text(encoding="utf-8")))
        return lots

    def lire(self, ident: str) -> JournalRangement:
        data = json.loads((self.dossier / f"{ident}.json").read_text(encoding="utf-8"))
        return JournalRangement(
            dossier=data["dossier"],
            destination=data["destination"],
            deplacements=[Deplacement(**d) for d in data["deplacements"]],
            erreurs=list(data.get("erreurs") or []),
            octets=int(data.get("octets") or 0),
            interrompu=bool(data.get("interrompu")),
        )

    def marquer_annule(self, ident: str) -> None:
        chemin = self.dossier / f"{ident}.json"
        data = json.loads(chemin.read_text(encoding="utf-8"))
        data["annule"] = True
        chemin.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
