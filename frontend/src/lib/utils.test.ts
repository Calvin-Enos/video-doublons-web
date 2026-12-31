import { describe, expect, it } from "vitest";
import { couleurCategorie, formaterTaille, tronquerMilieu } from "./utils";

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
    expect(couleurCategorie("unique")).toBe("vert");
  });

  it("formate une taille", () => {
    expect(formaterTaille(2048)).toBe("2 Ko");
  });
});
