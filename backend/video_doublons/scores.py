"""Score de ressemblance et raison lisible pour un membre de groupe."""

from __future__ import annotations

from typing import Any, Dict


def score_membre(copie: Dict[str, Any]) -> Dict[str, Any]:
    diff = copie.get("diff") or ""
    prudence = copie.get("prudence") or ""
    categorie = copie.get("categorie") or ""
    raisons = []
    if "copie exacte" in diff or categorie == "copie exacte":
        raisons.append("même contenu")
        score = 1.0
    else:
        score = 0.96
        if "son" in diff or "son" in prudence:
            raisons.append("son")
            score -= 0.04
        else:
            raisons.append("son")
        raisons.append("images clés")
        if "durée" in diff or diff.startswith("+") or diff.startswith("-") or "coupée" in prudence:
            raisons.append("durée")
            score -= 0.03
        if prudence and prudence not in raisons:
            raisons.append(prudence)
            score -= 0.05
    return {
        "score": round(max(score, 0.0), 3),
        "raison": ", ".join(raisons) if raisons else "son, images clés, durée",
    }
