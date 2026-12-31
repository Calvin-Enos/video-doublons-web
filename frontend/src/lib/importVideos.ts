export const TAILLE_MORCEAU = 8 * 1024 * 1024;

export const EXT_VIDEOS = [".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm", ".m4v", ".mpg", ".mpeg", ".ts", ".m2ts", ".vob"];

export type StatutImport = "en_attente" | "en_cours" | "termine" | "erreur" | "annule";

export type LigneImport = {
  id: string;
  nom: string;
  taille: number;
  recu: number;
  debit: number;
  statut: StatutImport;
  erreur?: string;
  relatif?: string;
  fichier?: File;
  url?: string;
  importId?: string;
};

export function estVideo(nom: string): boolean {
  const n = nom.toLowerCase();
  return EXT_VIDEOS.some((ext) => n.endsWith(ext));
}

export function totalFile(lignes: LigneImport[]) {
  const taille = lignes.reduce((s, l) => s + l.taille, 0);
  const recu = lignes.reduce((s, l) => s + l.recu, 0);
  const termines = lignes.filter((l) => l.statut === "termine").length;
  return { taille, recu, termines, total: lignes.length };
}

export function majProgression(ligne: LigneImport, recu: number, maintenant: number, precedent: number): LigneImport {
  const dt = Math.max(0.001, (maintenant - precedent) / 1000);
  const debit = Math.max(0, (recu - ligne.recu) / dt);
  return { ...ligne, recu, debit, statut: "en_cours" };
}

export function lignesDepuisFichiers(fichiers: { file: File; relatif?: string }[]): LigneImport[] {
  return fichiers
    .filter((item) => estVideo(item.file.name))
    .map((item, index) => ({
      id: `${Date.now()}-${index}-${item.file.name}`,
      nom: item.relatif || item.file.name,
      taille: item.file.size,
      recu: 0,
      debit: 0,
      statut: "en_attente" as const,
      relatif: item.relatif ? item.relatif.split("/").slice(0, -1).join("/") : "",
      fichier: item.file,
    }));
}

export async function lireEntree(entry: FileSystemEntry, prefixe = ""): Promise<{ file: File; relatif: string }[]> {
  if (entry.isFile) {
    const fichier = await new Promise<File>((resolve, reject) => (entry as FileSystemFileEntry).file(resolve, reject));
    return [{ file: fichier, relatif: `${prefixe}${fichier.name}` }];
  }
  if (!entry.isDirectory) return [];
  const lecteur = (entry as FileSystemDirectoryEntry).createReader();
  const enfants: FileSystemEntry[] = [];
  for (;;) {
    const lot = await new Promise<FileSystemEntry[]>((resolve, reject) => lecteur.readEntries(resolve, reject));
    if (!lot.length) break;
    enfants.push(...lot);
  }
  const sortie: { file: File; relatif: string }[] = [];
  for (const enfant of enfants) {
    sortie.push(...await lireEntree(enfant, `${prefixe}${entry.name}/`));
  }
  return sortie;
}
