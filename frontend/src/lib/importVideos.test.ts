import { describe, expect, it } from "vitest";
import { estVideo, lignesDepuisFichiers, majProgression, totalFile, type LigneImport } from "./importVideos";

describe("file d'import", () => {
  it("filtre les vidéos et garde le chemin relatif", () => {
    const video = new File([new Uint8Array([1, 2, 3])], "copie.mp4");
    const texte = new File(["x"], "notes.txt");
    const lignes = lignesDepuisFichiers([
      { file: video, relatif: "Saison/lot 01/copie.mp4" },
      { file: texte, relatif: "notes.txt" },
    ]);
    expect(lignes).toHaveLength(1);
    expect(lignes[0].nom).toBe("Saison/lot 01/copie.mp4");
    expect(lignes[0].relatif).toBe("Saison/lot 01");
    expect(estVideo("film.MKV")).toBe(true);
  });

  it("calcule le total, le débit et les statuts", () => {
    const base: LigneImport = { id: "1", nom: "a.mp4", taille: 1000, recu: 0, debit: 0, statut: "en_attente" };
    const avance = majProgression(base, 500, 2000, 1000);
    expect(avance.recu).toBe(500);
    expect(avance.debit).toBe(500);
    expect(avance.statut).toBe("en_cours");
    const total = totalFile([avance, { ...base, id: "2", statut: "termine", recu: 1000 }]);
    expect(total.total).toBe(2);
    expect(total.termines).toBe(1);
    expect(total.recu).toBe(1500);
  });
});
