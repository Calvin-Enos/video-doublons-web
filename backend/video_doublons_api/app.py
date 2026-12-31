"""Application FastAPI : jobs, SSE, résultats, streaming, rangement."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, Dict, Optional

import os

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from video_doublons import Moteur
from video_doublons.constantes import DOSSIER_DOUBLONS
from video_doublons.decisions import Decisions
from video_doublons.historique import Historique
from video_doublons.selection import RangementRefuse

from .apercu import apercu_rangement
from .chemins import (
    chemin_lisible,
    dossier_autorise,
    fichier_autorise,
    verifier_ecriture_doublons,
)
from .config import Config
from .jobs import Job, MagasinJobs
from .resultats import (
    appliquer_decisions,
    enrichir_resultat,
    meilleure_resolution,
    filtrer_trier_paginer,
    lignes_elements,
    lignes_groupes,
    lignes_videos,
    stats_depuis,
)
from .schemas import DemandeAnalyse, DemandeComparaison, DemandeRangement, JobResume, Page, Stats
from .demo import resultat_demo
from .import_videos import TAILLE_MORCEAU, MagasinImports
from .miniatures import CacheMedias, generer_bande
from .streaming import reponse_video


def creer_app(config: Optional[Config] = None) -> FastAPI:
    config = config or Config.depuis_env()
    moteur = Moteur(dossier_cache=config.dossier_cache)
    cache_medias = CacheMedias(config.dossier_cache)
    magasin = MagasinJobs(moteur, cache_medias, config.parallele_miniatures)
    decisions = Decisions(config.dossier_cache)
    historique = Historique(config.dossier_cache)
    imports = MagasinImports(
        config.dossier_cache, config.racines, config.import_taille_max, config.import_dossier,
        config.import_timeout, config.import_redirections,
    )

    app = FastAPI(
        title="Doublons vidéo",
        description=(
            "API de détection, consultation et rangement des vidéos en double. "
            "Les analyses tournent en tâche de fond. Les chemins renvoyés sont toujours "
            "absolus, avec le dossier parent et le nom de fichier séparés."
        ),
        version="0.3.0",
    )
    app.state.config = config
    app.state.moteur = moteur
    app.state.magasin = magasin
    app.state.cache_medias = cache_medias
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def job_ou_404(job_id: str) -> Job:
        job = magasin.obtenir(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="job introuvable")
        return job

    def resultat_termine(job: Job):
        if job.statut != "termine" or job.resultat is None:
            raise HTTPException(status_code=409, detail=f"résultat indisponible (statut : {job.statut})")
        return job.resultat

    @app.get("/api/sante", summary="État du service", tags=["service"])
    def sante():
        return {
            "statut": "ok",
            "outils": moteur.outils(),
            "cache": moteur.etat_cache(),
            "racines": [str(r) for r in config.racines],
        }

    @app.get("/api/config", summary="Configuration visible", tags=["service"])
    def lire_config():
        return {
            "racines": [chemin_lisible(r) for r in config.racines],
            "cache": chemin_lisible(config.dossier_cache),
            "dossier_doublons": DOSSIER_DOUBLONS,
            "import_taille_max": config.import_taille_max,
            "import_dossier": config.import_dossier,
            "import_morceau": TAILLE_MORCEAU,
        }

    @app.post("/api/imports", summary="Ouvrir un import par morceaux", tags=["import"])
    def creer_import(demande: Dict[str, Any]):
        session = imports.creer(
            str(demande.get("nom") or ""),
            int(demande.get("taille") or 0),
            demande.get("racine"),
            str(demande.get("relatif") or ""),
        )
        return {
            "id": session.id,
            "offset": session.offset,
            "taille": session.taille,
            "morceau": TAILLE_MORCEAU,
            "dossier": chemin_lisible(session.dossier),
        }

    @app.get("/api/imports/{import_id}", summary="Offset d'un import pour reprise", tags=["import"])
    def lire_import(import_id: str):
        session = imports.obtenir(import_id)
        return {"id": session.id, "offset": session.offset, "taille": session.taille, "statut": session.statut}

    @app.patch("/api/imports/{import_id}", summary="Envoyer un morceau", tags=["import"])
    async def envoyer_morceau(import_id: str, request: Request):
        brut = request.headers.get("upload-offset") or request.headers.get("Upload-Offset") or "0"
        try:
            offset = int(brut)
        except ValueError as e:
            raise HTTPException(status_code=400, detail="offset invalide") from e
        donnees = await request.body()
        session = imports.ecrire(import_id, offset, donnees)
        return {"id": session.id, "offset": session.offset, "taille": session.taille}

    @app.post("/api/imports/{import_id}/terminer", summary="Vérifier et ranger le fichier importé", tags=["import"])
    def terminer_import(import_id: str):
        return imports.terminer(import_id)

    @app.delete("/api/imports/{import_id}", summary="Annuler un import", tags=["import"])
    def annuler_import(import_id: str):
        imports.annuler(import_id)
        return {"statut": "annule"}

    @app.post("/api/imports/url", summary="Télécharger des URL vidéo directes", tags=["import"])
    def importer_urls(demande: Dict[str, Any]):
        job = imports.lancer_urls(demande.get("urls") or [], demande.get("racine"))
        return {"id": job.id, "statut": job.statut}

    @app.get("/api/imports/url/{job_id}/evenements", summary="Progression d'un import URL (SSE)", tags=["import"])
    async def evenements_import_url(job_id: str):
        job = imports.jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="import URL introuvable")

        async def flux():
            index = 0
            while True:
                lot = job.evenements[index:]
                index = len(job.evenements)
                for evenement in lot:
                    yield f"event: {evenement['type']}\ndata: {json.dumps(evenement['donnees'], ensure_ascii=False)}\n\n"
                if job.statut not in ("en_attente", "en_cours") and index >= len(job.evenements):
                    break
                await asyncio.sleep(0.05)

        return StreamingResponse(flux(), media_type="text/event-stream", headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        })

    @app.post("/api/analyses", summary="Lancer une analyse", tags=["jobs"], response_model=JobResume)
    def lancer_analyse(demande: DemandeAnalyse):
        dossier = dossier_autorise(demande.dossier, config.racines)
        job = magasin.creer_analyse(str(dossier), demande.ssd)
        return job.resume()

    @app.post("/api/comparaisons", summary="Lancer une comparaison A/B", tags=["jobs"],
              response_model=JobResume)
    def lancer_comparaison(demande: DemandeComparaison):
        dossier_a = dossier_autorise(demande.dossier_a, config.racines)
        dossier_b = dossier_autorise(demande.dossier_b, config.racines)
        if dossier_a == dossier_b:
            raise HTTPException(status_code=400, detail="les deux chemins désignent le même dossier")
        job = magasin.creer_comparaison(str(dossier_a), str(dossier_b), demande.internes, demande.ssd)
        return job.resume()

    @app.get("/api/jobs", summary="Lister les jobs", tags=["jobs"])
    def lister_jobs():
        return [j.resume() for j in magasin.lister()]

    @app.get("/api/jobs/{job_id}", summary="Statut d'un job", tags=["jobs"], response_model=JobResume)
    def lire_job(job_id: str):
        return job_ou_404(job_id).resume()

    @app.post("/api/jobs/{job_id}/annuler", summary="Annuler un job en cours", tags=["jobs"],
              response_model=JobResume)
    def annuler_job(job_id: str):
        job = job_ou_404(job_id)
        magasin.annuler(job)
        return job.resume()

    @app.get("/api/jobs/{job_id}/evenements", summary="Progression en direct (SSE)", tags=["jobs"])
    async def evenements(job_id: str):
        job = job_ou_404(job_id)

        async def flux():
            index = 0
            while True:
                lot = job.evenements[index:]
                index = len(job.evenements)
                statut = job.statut
                for evenement in lot:
                    yield f"event: {evenement['type']}\ndata: {json.dumps(evenement['donnees'], ensure_ascii=False)}\n\n"
                if statut not in ("en_attente", "en_cours") and index >= len(job.evenements):
                    yield f"event: fin\ndata: {json.dumps({'statut': statut}, ensure_ascii=False)}\n\n"
                    break
                await asyncio.sleep(0.05)

        return StreamingResponse(flux(), media_type="text/event-stream", headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        })

    @app.get("/api/jobs/{job_id}/resultat", summary="Résultat complet", tags=["resultats"])
    def lire_resultat(job_id: str):
        data = enrichir_resultat(resultat_termine(job_ou_404(job_id)))
        ranges = set()
        for lot in historique.lister():
            if not lot.get("annule"):
                for dep in lot.get("deplacements") or []:
                    ranges.add(dep.get("source") or "")
        return appliquer_decisions(data, decisions, ranges)

    @app.get("/api/jobs/{job_id}/stats", summary="Statistiques du résultat", tags=["resultats"],
             response_model=Stats)
    def lire_stats(job_id: str):
        return stats_depuis(resultat_termine(job_ou_404(job_id)))

    @app.get("/api/jobs/{job_id}/videos", summary="Vidéos paginées", tags=["resultats"],
             response_model=Page)
    def lister_videos(
        job_id: str,
        recherche: Optional[str] = Query(default=None, description="Filtre sur le chemin ou le nom"),
        tri: str = Query(default="nom"),
        ordre: str = Query(default="asc"),
        page: int = Query(default=1, ge=1),
        taille: int = Query(default=50, ge=1, le=500),
    ):
        data = enrichir_resultat(resultat_termine(job_ou_404(job_id)))
        return filtrer_trier_paginer(lignes_videos(data), recherche=recherche, tri=tri,
                                     ordre=ordre, page=page, taille=taille)

    @app.get("/api/jobs/{job_id}/groupes", summary="Groupes paginés", tags=["resultats"],
             response_model=Page)
    def lister_groupes(
        job_id: str,
        recherche: Optional[str] = Query(default=None),
        tri: str = Query(default="nom"),
        ordre: str = Query(default="asc"),
        page: int = Query(default=1, ge=1),
        taille: int = Query(default=50, ge=1, le=500),
    ):
        data = enrichir_resultat(resultat_termine(job_ou_404(job_id)))
        groupes = []
        for g in lignes_groupes(data):
            groupes.append({
                **g,
                "chemin": g["reference"]["chemin"],
                "nom": g["reference"]["nom"],
                "dossier": g["reference"]["dossier"],
                "taille": sum(m.get("taille") or 0 for m in g.get("membres") or []),
            })
        return filtrer_trier_paginer(groupes, recherche=recherche, tri=tri, ordre=ordre,
                                     page=page, taille=taille)

    @app.get("/api/jobs/{job_id}/elements", summary="Doublons, extraits et paires à vérifier",
             tags=["resultats"], response_model=Page)
    def lister_elements(
        job_id: str,
        recherche: Optional[str] = Query(default=None),
        categorie: Optional[str] = Query(default=None, description="copie exacte, doublon, peut-être coupée, extrait"),
        a_ranger: Optional[bool] = Query(default=None),
        tri: str = Query(default="nom"),
        ordre: str = Query(default="asc"),
        page: int = Query(default=1, ge=1),
        taille: int = Query(default=50, ge=1, le=500),
    ):
        data = enrichir_resultat(resultat_termine(job_ou_404(job_id)))
        return filtrer_trier_paginer(
            lignes_elements(data), recherche=recherche, categorie=categorie, a_ranger=a_ranger,
            tri=tri, ordre=ordre, page=page, taille=taille)

    @app.get("/api/jobs/{job_id}/rangement/apercu", summary="Aperçu du rangement (simulation)",
             tags=["rangement"])
    def apercu(job_id: str):
        resultat = resultat_termine(job_ou_404(job_id))
        plan = apercu_rangement(resultat)
        for dest in plan.get("destinations") or [plan["destination"]]:
            verifier_ecriture_doublons(Path(dest["chemin"]), config.racines)
        return plan

    @app.post("/api/jobs/{job_id}/rangement/apercu", summary="Aperçu du rangement pour une sélection",
              tags=["rangement"])
    def apercu_selection(job_id: str, demande: DemandeRangement):
        resultat = resultat_termine(job_ou_404(job_id))
        try:
            plan = apercu_rangement(resultat, demande.chemins, demande.conserves)
        except RangementRefuse as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        for dest in plan.get("destinations") or [plan["destination"]]:
            verifier_ecriture_doublons(Path(dest["chemin"]), config.racines)
        return plan

    @app.post("/api/jobs/{job_id}/ranger", summary="Ranger les doublons dans _doublons",
              tags=["rangement"])
    def ranger(job_id: str, demande: DemandeRangement):
        job = job_ou_404(job_id)
        resultat = resultat_termine(job)
        try:
            plan = apercu_rangement(resultat, demande.chemins, demande.conserves)
        except RangementRefuse as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        for dest in plan.get("destinations") or [plan["destination"]]:
            verifier_ecriture_doublons(Path(dest["chemin"]), config.racines)
        if not demande.confirmer:
            return plan
        journal = moteur.ranger(resultat, chemins=demande.chemins, conserves=demande.conserves)
        job.journal = journal
        historique.ajouter(journal)
        return {
            "simulation": False,
            "journal": journal.to_dict(),
            "deplacements": [
                {
                    "source": chemin_lisible(d.source),
                    "destination": chemin_lisible(d.destination),
                    "taille": d.taille,
                    "categorie": d.categorie,
                }
                for d in journal.deplacements
            ],
        }

    @app.post("/api/jobs/{job_id}/rangement/annuler", summary="Annuler le dernier rangement",
              tags=["rangement"])
    def annuler_rangement(job_id: str):
        job = job_ou_404(job_id)
        if job.journal is None:
            raise HTTPException(status_code=409, detail="aucun rangement à annuler")
        retour = moteur.annuler(job.journal)
        job.journal = None
        return {
            "journal": retour.to_dict(),
            "deplacements": [
                {
                    "source": chemin_lisible(d.source),
                    "destination": chemin_lisible(d.destination),
                    "taille": d.taille,
                    "categorie": d.categorie,
                }
                for d in retour.deplacements
            ],
        }

    @app.get("/api/videos/flux", summary="Lire une vidéo (HTTP Range)", tags=["videos"])
    def flux_video(request: Request, chemin: str = Query(description="Chemin absolu de la vidéo")):
        fichier = fichier_autorise(chemin, config.racines)
        return reponse_video(fichier, request)

    def servir_media(request: Request, fichier: Path, mime: str, repli: bool = False):
        st = fichier.stat()
        etag = f'"{st.st_mtime_ns:x}-{st.st_size:x}"'
        if request.headers.get("if-none-match") == etag:
            return Response(status_code=304, headers={"ETag": etag})
        headers = {
            "ETag": etag,
            "Cache-Control": "private, max-age=3600, must-revalidate",
        }
        if repli:
            headers["X-Miniature-Repli"] = "1"
        return FileResponse(fichier, media_type=mime, headers=headers)

    @app.get("/api/videos/miniature", summary="Miniature WebP d'une vidéo", tags=["videos"])
    def miniature(
        request: Request,
        chemin: str = Query(description="Chemin absolu de la vidéo"),
        taille: int = Query(default=160, description="Largeur : 80, 160 ou 320"),
    ):
        fichier = fichier_autorise(chemin, config.racines)
        image = cache_medias.miniature(fichier, taille)
        meta = cache_medias.meta(fichier) or {}
        return servir_media(request, image, "image/webp", bool(meta.get("repli")))

    @app.get("/api/videos/apercu", summary="Planche d'aperçu au survol", tags=["videos"])
    def apercu_video(request: Request, chemin: str = Query(description="Chemin absolu de la vidéo")):
        fichier = fichier_autorise(chemin, config.racines)
        image = cache_medias.apercu(fichier)
        meta = cache_medias.meta(fichier) or {}
        return servir_media(request, image, "image/webp", bool(meta.get("repli")))

    @app.get("/api/videos/apercu/meta", summary="Métadonnées de la planche d'aperçu", tags=["videos"])
    def apercu_meta(chemin: str = Query(description="Chemin absolu de la vidéo")):
        fichier = fichier_autorise(chemin, config.racines)
        cache_medias.apercu(fichier)
        meta = cache_medias.meta(fichier) or {}
        return {
            "chemin": chemin_lisible(fichier),
            "repli": bool(meta.get("repli")),
            "erreur": meta.get("erreur"),
            "instant": meta.get("instant"),
            "apercu": meta.get("apercu"),
            "url": f"/api/videos/apercu?chemin={chemin}",
        }

    @app.get("/api/demo", summary="Jeu de démonstration à l'échelle", tags=["resultats"])
    def demo():
        return resultat_demo()

    @app.get("/api/derniere-analyse", summary="Dernière analyse enregistrée", tags=["resultats"])
    def derniere_analyse():
        fichier = config.dossier_cache / "derniere-analyse.json"
        if not fichier.is_file():
            raise HTTPException(status_code=404, detail="aucune analyse enregistrée")
        return json.loads(fichier.read_text(encoding="utf-8"))

    @app.post("/api/jobs/{job_id}/groupes/ignorer", summary="Ignorer un groupe", tags=["groupes"])
    def ignorer_groupe(job_id: str, demande: Dict[str, Any]):
        data = lire_resultat(job_id)
        decisions.ignorer(data["dossier"]["chemin"], demande["groupe"])
        return lire_resultat(job_id)

    @app.post("/api/jobs/{job_id}/groupes/retirer", summary="Retirer une vidéo d'un groupe", tags=["groupes"])
    def retirer_du_groupe(job_id: str, demande: Dict[str, Any]):
        data = lire_resultat(job_id)
        decisions.retirer(data["dossier"]["chemin"], demande["groupe"], demande["chemin"])
        return lire_resultat(job_id)

    @app.post("/api/jobs/{job_id}/groupes/conserver", summary="Choisir l'original d'un groupe", tags=["groupes"])
    def conserver_original(job_id: str, demande: Dict[str, Any]):
        data = lire_resultat(job_id)
        decisions.choisir(data["dossier"]["chemin"], demande["groupe"], demande["chemin"])
        return lire_resultat(job_id)

    @app.get("/api/jobs/{job_id}/meilleure-resolution", summary="Garder la meilleure résolution", tags=["groupes"])
    def garder_meilleure(job_id: str):
        return meilleure_resolution(lire_resultat(job_id))

    @app.get("/api/rangements", summary="Historique des rangements", tags=["rangement"])
    def lister_rangements():
        return historique.lister()

    @app.post("/api/rangements/{ident}/annuler", summary="Annuler un lot de rangement", tags=["rangement"])
    def annuler_lot(ident: str):
        journal = historique.lire(ident)
        retour = moteur.annuler(journal)
        historique.marquer_annule(ident)
        return retour.to_dict()

    @app.get("/api/videos/bande", summary="Bande de 3 à 5 images", tags=["videos"])
    def bande_video(chemin: str = Query(description="Chemin absolu de la vidéo")):
        fichier = fichier_autorise(chemin, config.racines)
        images = generer_bande(fichier, config.dossier_cache)
        return {
            "chemin": chemin_lisible(fichier),
            "images": [f"/api/videos/bande/image?chemin={chemin}&index={i}" for i, _ in enumerate(images)],
        }

    @app.get("/api/videos/bande/image", summary="Une image de la bande", tags=["videos"])
    def bande_image(chemin: str, index: int = 0):
        fichier = fichier_autorise(chemin, config.racines)
        images = generer_bande(fichier, config.dossier_cache)
        if index < 0 or index >= len(images):
            raise HTTPException(status_code=404, detail="image introuvable")
        return FileResponse(images[index], media_type="image/webp")

    front = Path(os.environ.get("VIDEO_DOUBLONS_FRONT", ""))
    if front.is_dir():
        app.mount("/", StaticFiles(directory=front, html=True), name="front")

    return app


app = creer_app()
