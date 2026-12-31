export type Chemin = { chemin: string; dossier: string; nom: string };

export type Video = {
  chemin: string;
  dossier: string;
  nom: string;
  taille: number;
  duree: number;
  largeur: number;
  hauteur: number;
  codec: string;
  debit?: number;
  date?: string;
  bande?: string;
  flux: string;
  miniature: string;
  apercu: string;
  apercu_meta: string;
};

export type Element = {
  video: Video;
  reference: Video;
  categorie: string;
  a_ranger: boolean;
  prudence: string;
  diff: string;
};

async function lire(reponse: Response) {
  if (!reponse.ok) {
    let detail = reponse.statusText;
    try {
      const data = await reponse.json();
      detail = data.detail || detail;
    } catch {
      /* corps non JSON */
    }
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return reponse.json();
}

export const api = {
  config: () => fetch("/api/config").then(lire),
  sante: () => fetch("/api/sante").then(lire),
  analyser: (dossier: string) =>
    fetch("/api/analyses", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ dossier }),
    }).then(lire),
  comparer: (dossier_a: string, dossier_b: string, internes: boolean) =>
    fetch("/api/comparaisons", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ dossier_a, dossier_b, internes }),
    }).then(lire),
  demo: () => fetch("/api/demo").then(lire),
  ignorer: (id: string, groupe: string) =>
    fetch(`/api/jobs/${id}/groupes/ignorer`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ groupe }),
    }).then(lire),
  retirer: (id: string, groupe: string, chemin: string) =>
    fetch(`/api/jobs/${id}/groupes/retirer`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ groupe, chemin }),
    }).then(lire),
  job: (id: string) => fetch(`/api/jobs/${id}`).then(lire),
  annulerJob: (id: string) => fetch(`/api/jobs/${id}/annuler`, { method: "POST" }).then(lire),
  resultat: (id: string) => fetch(`/api/jobs/${id}/resultat`).then(lire),
  apercu: (id: string, chemins?: string[], conserves?: string[]) =>
    fetch(`/api/jobs/${id}/rangement/apercu`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ confirmer: false, chemins: chemins ?? null, conserves: conserves ?? null }),
    }).then(lire),
  ranger: (id: string, confirmer: boolean, chemins?: string[], conserves?: string[]) =>
    fetch(`/api/jobs/${id}/ranger`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ confirmer, chemins: chemins ?? null, conserves: conserves ?? null }),
    }).then(lire),
  annulerRangement: (id: string) =>
    fetch(`/api/jobs/${id}/rangement/annuler`, { method: "POST" }).then(lire),
  conserver: (id: string, groupe: string, chemin: string) =>
    fetch(`/api/jobs/${id}/groupes/conserver`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ groupe, chemin }),
    }).then(lire),
  meilleureResolution: (id: string) => fetch(`/api/jobs/${id}/meilleure-resolution`).then(lire),
  rangements: () => fetch("/api/rangements").then(lire),
  annulerLot: (id: string) => fetch(`/api/rangements/${id}/annuler`, { method: "POST" }).then(lire),
};
