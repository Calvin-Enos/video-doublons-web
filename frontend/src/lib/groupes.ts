import type { Element, Video } from "@/lib/api";

export type LigneGroupe = {
  video: Video;
  categorie: string;
  aRanger: boolean;
  conserve: boolean;
  reference: Video;
};

export type GroupeVue = {
  numero: number;
  conserve: Video;
  lignes: LigneGroupe[];
  recuperable: number;
};

export function construireGroupes(
  resultat: any,
  conserves: Record<string, string>,
): { groupes: GroupeVue[]; uniques: Video[]; lignes: LigneGroupe[]; verifies: string[] } {
  if (!resultat) return { groupes: [], uniques: [], lignes: [], verifies: [] };
  if (resultat.type !== "analyse") {
    const lignes: LigneGroupe[] = [...(resultat.deja || []), ...(resultat.a_verifier || [])].map((e: Element) => ({
      video: e.video,
      categorie: e.categorie,
      aRanger: e.a_ranger,
      conserve: false,
      reference: e.reference,
    }));
    const refs = new Map<string, Video>();
    for (const e of resultat.deja || []) refs.set(e.reference.chemin, e.reference);
    const groupes: GroupeVue[] = [...refs.values()].map((reference, index) => {
      const copies = lignes.filter((l) => l.reference.chemin === reference.chemin);
      const garde: LigneGroupe = {
        video: reference,
        categorie: "conservé",
        aRanger: false,
        conserve: true,
        reference,
      };
      return {
        numero: index + 1,
        conserve: reference,
        lignes: [garde, ...copies],
        recuperable: copies.filter((l) => l.aRanger).reduce((s, l) => s + l.video.taille, 0),
      };
    });
    const uniques: Video[] = [...(resultat.seulement_a || []), ...(resultat.seulement_b || [])];
    return { groupes, uniques, lignes: groupes.flatMap((g) => g.lignes), verifies: [] };
  }

  const copies = new Map<string, Element>();
  for (const groupe of resultat.groupes || []) {
    for (const item of groupe.copies || []) copies.set(item.video.chemin, item);
  }
  for (const item of [...(resultat.doublons || []), ...(resultat.extraits || []), ...(resultat.a_ranger || [])]) {
    copies.set(item.video.chemin, item);
  }
  const groupes: GroupeVue[] = [];
  const dansGroupe = new Set<string>();
  (resultat.groupes || []).forEach((groupe: any, index: number) => {
    const membres: Video[] = groupe.membres || [];
    membres.forEach((v) => dansGroupe.add(v.chemin));
    const defaut = groupe.reference as Video;
    const choisi = conserves[defaut.chemin];
    const conserve = membres.find((v) => v.chemin === choisi) || defaut;
    const lignes: LigneGroupe[] = membres.map((video) => {
      const item = copies.get(video.chemin);
      const estConserve = video.chemin === conserve.chemin;
      return {
        video,
        categorie: estConserve ? "conservé" : (item?.categorie || "doublon"),
        aRanger: !estConserve && (item ? item.a_ranger || video.chemin === defaut.chemin : video.chemin === defaut.chemin),
        conserve: estConserve,
        reference: conserve,
      };
    });
    lignes.sort((a, b) => Number(b.conserve) - Number(a.conserve));
    const recuperable = lignes.filter((l) => l.aRanger).reduce((s, l) => s + l.video.taille, 0);
    groupes.push({ numero: index + 1, conserve, lignes, recuperable });
  });
  const verifies = new Set<string>();
  for (const item of resultat.a_verifier || []) {
    for (const cote of [item.a, item.b]) {
      if (cote?.chemin) verifies.add(cote.chemin);
    }
  }
  const uniques = (resultat.videos || []).filter((v: Video) => !dansGroupe.has(v.chemin));
  const lignes = groupes.flatMap((g) => g.lignes);
  return { groupes, uniques, lignes, verifies: [...verifies] };
}

export function espaceRecuperable(groupes: GroupeVue[]): number {
  return groupes.reduce((s, g) => s + g.recuperable, 0);
}
