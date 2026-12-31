export { cn } from "cn";

const FORMAT_ENTIER = new Intl.NumberFormat("fr-FR");
const FORMAT_DECIMAL_1 = new Intl.NumberFormat("fr-FR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const FORMAT_DECIMAL_2 = new Intl.NumberFormat("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export function formaterNombre(n: number): string {
  return FORMAT_ENTIER.format(n);
}

export function formaterTaille(octets: number): string {
  if (octets < 1024) return `${FORMAT_ENTIER.format(octets)} o`;
  if (octets < 1024 ** 2) return `${FORMAT_ENTIER.format(Math.round(octets / 1024))} Ko`;
  if (octets < 1024 ** 3) return `${FORMAT_DECIMAL_1.format(octets / 1024 ** 2)} Mo`;
  return `${FORMAT_DECIMAL_2.format(octets / 1024 ** 3)} Go`;
}

const FORMAT_DATE = new Intl.DateTimeFormat("fr-FR", {
  day: "numeric",
  month: "long",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

export function formaterDate(valeur?: string): string {
  if (!valeur) return "";
  const date = new Date(valeur);
  if (Number.isNaN(date.getTime())) return valeur;
  return FORMAT_DATE.format(date).replace(" à ", ", ");
}

export function formaterDuree(secondes: number): string {
  const s = Math.round(secondes || 0);
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const r = s % 60;
  return `${h}:${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
}

export function formaterScore(score: number): string {
  const pourcent = score <= 1 ? score * 100 : score;
  return `${FORMAT_ENTIER.format(Math.round(pourcent))} %`;
}

export const ORDRE_CATEGORIES = ["copie exacte", "doublon", "extrait", "peut-être coupée", "à vérifier", "conservé"];

export function cheminRelatif(chemin: string, racine: string): string {
  if (racine && chemin.startsWith(racine)) {
    return chemin.slice(racine.length).replace(/^[\\/]/, "") || chemin;
  }
  return chemin.split(/[/\\]/).pop() || chemin;
}

export function separateurChemin(chemin: string): string {
  return chemin.includes("\\") ? "\\" : "/";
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
  return `${FORMAT_ENTIER.format(n)} ${mot}`;
}

export type CouleurBadge = "vert" | "jaune" | "orange" | "rouge" | "bleu";

export function couleurCategorie(categorie: string, _aRanger = false): CouleurBadge {
  if (categorie === "copie exacte") return "rouge";
  if (categorie === "peut-être coupée" || categorie === "à vérifier") return "jaune";
  if (categorie === "extrait" || categorie === "doublon") return "orange";
  if (categorie === "conservé" || categorie === "unique") return "vert";
  return "bleu";
}

export function couleurSegment(categorie: string): string {
  if (categorie === "copie exacte") return "var(--badge-exacte)";
  if (categorie === "peut-être coupée" || categorie === "à vérifier") return "var(--badge-coupe)";
  if (categorie === "extrait" || categorie === "doublon") return "var(--badge-doublon)";
  if (categorie === "conservé" || categorie === "unique") return "var(--badge-conserve)";
  return "var(--ink)";
}
