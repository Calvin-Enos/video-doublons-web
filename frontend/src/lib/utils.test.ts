import { describe, expect, it } from "vitest";
import { couleurCategorie, formaterDate, formaterNombre, formaterTaille, pluriel, tronquerMilieu } from "./utils";

describe("utils", () => {
  it("tronque au milieu sans couper le nom de fichier", () => {
    const texte = "/videos/archives/long/chemin/film-final.mp4";
    const coupe = tronquerMilieu(texte, 24);
    expect(coupe.endsWith("film-final.mp4")).toBe(true);
    expect(coupe.includes("…")).toBe(true);
  });

  it("associe les couleurs de badges", () => {
    expect(couleurCategorie("copie exacte")).toBe("rouge");
    expect(couleurCategorie("peut-être coupée")).toBe("jaune");
    expect(couleurCategorie("doublon", true)).toBe("orange");
    expect(couleurCategorie("conservé")).toBe("vert");
  });

  it("formate une taille et le pluriel", () => {
    expect(formaterTaille(2048)).toBe("2 Ko");
    expect(pluriel(1, "ligne")).toBe("1 ligne");
    expect(pluriel(2, "ligne")).toBe("2 lignes");
  });

  it("formate les nombres en français", () => {
    expect(formaterNombre(1000)).toBe("1\u202f000");
    expect(formaterTaille(19_818_086)).toBe("18,9 Mo");
    expect(pluriel(1000, "vidéo")).toBe("1\u202f000 vidéos");
    expect(formaterDate("2024-06-01T12:00:00+00:00")).toBe("1 juin 2024, 12:00");
  });
});
