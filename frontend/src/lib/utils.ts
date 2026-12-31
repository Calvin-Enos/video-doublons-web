export { cn } from "cn";

export function formaterTaille(octets: number): string {
  if (octets < 1024) return `${octets} o`;
  if (octets < 1024 ** 2) return `${(octets / 1024).toFixed(0)} Ko`;
  if (octets < 1024 ** 3) return `${(octets / 1024 ** 2).toFixed(1)} Mo`;
  return `${(octets / 1024 ** 3).toFixed(2)} Go`;
}

export function formaterDuree(secondes: number): string {
  const s = Math.round(secondes || 0);
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const r = s % 60;
  return `${h}:${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
}

export function tronquerMilieu(texte: string, max = 42): string {
  if (texte.length <= max) return texte;
  const nom = texte.split(/[/\\]/).pop() || texte;
  if (nom.length >= max - 1) return `…${nom.slice(-(max - 1))}`;
  const reste = max - nom.length - 1;
  return `${texte.slice(0, Math.max(reste, 4))}…${nom}`;
}

export function pluriel(n: number, singulier: string, plurielMot?: string): string {
  const mot = n === 1 ? singulier : (plurielMot || `${singulier}s`);
  return `${n} ${mot}`;
}

export type CouleurBadge = "vert" | "jaune" | "orange" | "rouge" | "bleu";

export function couleurCategorie(categorie: string, aRanger = false): CouleurBadge {
  if (categorie === "copie exacte") return "rouge";
  if (categorie === "peut-être coupée" || categorie === "à vérifier") return "jaune";
  if (categorie === "extrait" || categorie === "doublon") return aRanger ? "orange" : "vert";
  if (categorie === "conservé" || categorie === "unique") return "vert";
  return "bleu";
}
